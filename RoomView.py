import math
import os

from PyQt5.QtCore import QEvent, QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QKeySequence, QMouseEvent, QPainter, QPen, QPixmap, QTransform
from PyQt5.QtWidgets import QApplication, QFrame, QGraphicsItem, QGraphicsScene, QGraphicsView, QMenu, QMessageBox

import room
from DeskItem import STEP, STUDENT_DRAG, DeskItem, drag_student
from RotateHandle import RotateHandle, Turning, direction

ARROWS = {Qt.Key_Up: (-1, 0), Qt.Key_Down: (1, 0), Qt.Key_Left: (0, -1), Qt.Key_Right: (0, 1)}
MIN_ZOOM, MAX_ZOOM = 0.05, 3
MAX_FITTED_ZOOM = 1.5  # a class with few desks does not fill the whole screen
ZOOM_STEP = 1.25
PHOTO_SIDE = 300  # pixels: photos are kept no larger than they are ever shown
MAX_HISTORY = 100


class RoomView(QGraphicsView):
    """The canvas: the room with its desks and the students at them.

    Dragging moves either students or desks, see set_moving_desks(). Changes of the desks are made here and reported
    with "changed". Clicks and drops of students are only reported: ClassTab decides what happens then.
    """
    message = pyqtSignal(str)
    changed = pyqtSignal()        # the desks, the floor, or after undo and redo also the students
    floor_changed = pyqtSignal()
    zoom_changed = pyqtSignal(float)
    # The row and col of a desk can be fractions, see room.py. As "int", Qt would cut them off.
    seat_clicked = pyqtSignal(object, object)          # row, col of the desk
    floor_clicked = pyqtSignal()
    student_dropped = pyqtSignal(str, object, object)  # student ID, row, col
    remove_requested = pyqtSignal(object, object)      # row, col

    def __init__(self, students):
        """students: {student_id: Student} of the class. The same dict as in ClassTab, so it is always up to date."""
        super().__init__()
        self.students = students
        self.desks = []  # DeskItem
        self.floor = (room.DESK, room.DESK)  # (depth, width) of the room, see room.py
        self.history = []  # (floor, what state() and angles() returned) before each change
        self.moving_desks = False
        self.undone = []  # the same for every step that undo() took back
        self.key_entry = None  # the entry of the history that belongs to the key that is held down
        self.pressed = None  # (desk or None, position) where the left button went down, until it is a click or a drag
        self.turning = None  # what the user turns with the handle at the moment, see RotateHandle.py
        self.is_handle_shown = False
        self.fitted = True  # does the zoom follow the size of the window?
        self.photos = {}  # {(path, time of the last change): (QPixmap, its width divided by its height) or None}
        self.setScene(QGraphicsScene(self))
        self.scene().selectionChanged.connect(self.viewport().update)  # the handle is not an item of the scene
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setFrameShape(QFrame.NoFrame)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setAcceptDrops(True)
        self.show_whole_class()

    # --- what is shown ---

    def state(self):
        """{(row, col): student ID or None} of all desks as they stand now."""
        return {desk.place: desk.student_id for desk in self.desks}

    def angles(self):
        """{(row, col): angle} of the desks that do not stand straight."""
        return {desk.place: desk.angle for desk in self.desks if desk.angle}

    def desk_at(self, place):
        """The DeskItem at this (row, col)."""
        return next(desk for desk in self.desks if desk.place == place)

    def get_room(self):
        """(floor, sorted desks, {desk: angle}, {desk: student_id})"""
        desks = self.state()
        students = {desk: student_id for desk, student_id in desks.items() if student_id}
        return self.floor, sorted(desks), self.angles(), students

    def show_state(self, floor, desks, angles):
        """Show this floor and these desks instead of the ones that are there.

        floor: (depth, width). desks: {(row, col): student ID, or None for a free desk}. angles: {(row, col): angle}
        """
        self.floor = floor
        self.pressed = None
        self.turning = None
        for desk in self.desks:
            self.scene().removeItem(desk)
        self.desks = []
        for place, student_id in desks.items():
            self.add(place, angles.get(place, 0))
            self.show_student(self.desks[-1], student_id)
        self.number_desks()
        self.update_area()
        self.floor_changed.emit()

    def add(self, place, angle=0):
        desk = DeskItem(place, angle)
        self._make_movable(desk)
        self.desks.append(desk)
        self.scene().addItem(desk)
        return desk

    def number_desks(self):
        """The seats are numbered in reading order."""
        for number, desk in enumerate(sorted(self.desks, key=lambda desk: desk.place), 1):
            desk.set_number(number)

    def show_seating(self, seating_arrangement):
        """Show the students at their desks. Also needed after a change of names or photos."""
        for desk in self.desks:
            self.show_student(desk, seating_arrangement.get(desk.place))

    def show_student(self, desk, student_id):
        student = self.students.get(student_id)
        if student is None:  # also someone who is no longer in the class, after undo or redo
            desk.assign_student(None)
        else:
            desk.assign_student(student_id, student, self.photo(student.photo_path))

    def photo(self, path):
        """(QPixmap, its width divided by its height), or None if there is no photo that can be read."""
        try:
            key = path, os.stat(path).st_mtime_ns
        except (OSError, ValueError):
            return None
        if key not in self.photos:
            photo, self.photos[key] = QPixmap(path), None
            if not photo.isNull():
                shape = photo.width() / photo.height()
                if max(photo.width(), photo.height()) > PHOTO_SIDE:
                    photo = photo.scaled(PHOTO_SIDE, PHOTO_SIDE, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                if not photo.isNull():  # a thin line has nothing left after that
                    self.photos[key] = photo, shape
        return self.photos[key]

    def highlight(self, place):
        """Highlight the desk at this place and no other one."""
        for desk in self.desks:
            desk.set_highlighted(desk.place == place)

    def floor_area(self):
        return QRectF(0, 0, self.floor[1] * STEP, self.floor[0] * STEP)

    def drawBackground(self, painter, area):
        """The floor. While desks are moved, lines at every step show where a desk snaps into place."""
        painter.fillRect(area, QColor("#d9d9d9"))
        floor = self.floor_area()
        painter.fillRect(floor, Qt.white)
        if not self.moving_desks:
            return
        painter.setPen(QPen(QColor("#ececec"), 0))
        for col in range(1, self.floor[1]):
            painter.drawLine(QPointF(col * STEP, 0), QPointF(col * STEP, floor.bottom()))
        for row in range(1, self.floor[0]):
            painter.drawLine(QPointF(0, row * STEP), QPointF(floor.right(), row * STEP))

    def drawForeground(self, painter, area):
        """The handle to turn the selected desks."""
        turning = self.turning
        handle = turning.handle if turning else self.handle()
        self.is_handle_shown = bool(handle)
        if turning:
            handle.paint(painter, turning.degrees, not turning.problem)
        elif handle:
            handle.paint(painter)

    # --- students or desks ---

    def set_moving_desks(self, moving_desks):
        """Does dragging move desks? Otherwise it moves students."""
        centre = self.mapToScene(self.viewport().rect().center())
        self.moving_desks = moving_desks
        self.pressed = None
        self.stop_turning()
        self.viewport().unsetCursor()
        self.setDragMode(QGraphicsView.RubberBandDrag if moving_desks else QGraphicsView.NoDrag)
        for desk in self.desks:
            desk.setSelected(False)
            self._make_movable(desk)
        self.update_area()
        if not self.fitted:
            self.centerOn(centre)
        self.message.emit("")

    def _make_movable(self, desk):
        desk.setFlag(QGraphicsItem.ItemIsMovable, self.moving_desks)
        desk.setFlag(QGraphicsItem.ItemIsSelectable, self.moving_desks)

    # --- zoom ---

    def update_area(self):
        """What can be seen by scrolling: the whole floor to move desks, otherwise only the part with desks in it."""
        if self.moving_desks:
            area, edge = self.floor_area(), STEP / 2
        else:
            top, left, bottom, right = room.box([desk.place for desk in self.desks], self.angles())
            area, edge = QRectF(left * STEP, top * STEP, (right - left) * STEP, (bottom - top) * STEP), STEP / 6
        self.setSceneRect(area.adjusted(-edge, -edge, edge, edge))
        if self.fitted:
            self.fit()
        self.viewport().update()

    def zoom(self):
        """1 shows a desk 120 pixels wide."""
        return self.transform().m11()

    def show_whole_class(self):
        """Fit everything into the window, also when the size of the window changes later."""
        self.fitted = True
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.fit()

    def fit(self):
        area, space = self.sceneRect(), self.maximumViewportSize()
        if area.isEmpty() or space.isEmpty():
            return
        self._scale(min(MAX_FITTED_ZOOM, space.width() / area.width(), space.height() / area.height()))
        self.centerOn(area.center())

    def set_zoom(self, zoom):
        """Zoom in or out. From now on, the zoom stays if the size of the window changes."""
        self.fitted = False
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._scale(max(MIN_ZOOM, min(MAX_ZOOM, zoom)))

    def _scale(self, zoom):
        self.setTransform(QTransform.fromScale(zoom, zoom))
        self.zoom_changed.emit(zoom)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.fitted:
            self.fit()

    def scrollContentsBy(self, dx, dy):
        super().scrollContentsBy(dx, dy)
        if self.is_handle_shown:
            self.viewport().update()  # the handle stays in the visible part

    def wheelEvent(self, event):
        """With Ctrl, zoom to the desk under the mouse. Without it, scroll."""
        if self.turning:  # otherwise the mouse would point at another angle than the one that is shown
            event.accept()
        elif event.modifiers() & Qt.ControlModifier:
            if QApplication.mouseButtons() == Qt.NoButton:  # a desk may be in the air
                self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
                self.set_zoom(self.zoom() * ZOOM_STEP ** (event.angleDelta().y() / 120))
                self.setTransformationAnchor(QGraphicsView.AnchorViewCenter)
            event.accept()
        elif not self.fitted:
            super().wheelEvent(event)

    # --- changes ---

    def remember(self):
        """Call this before every change, also of the students: undo() comes back to here."""
        self.history.append(self.snapshot())
        del self.history[:-MAX_HISTORY]
        self.undone.clear()  # what was taken back does not fit to the new change

    def snapshot(self):
        return self.floor, self.state(), self.angles()

    def change(self, floor, desks, angles):
        """Replace the floor and all desks."""
        self.remember()
        self.show_state(floor, desks, angles)
        self.changed.emit()

    def undo(self):
        self._go_back(self.history, self.undone, "The last change is undone.", "There is nothing to undo.")

    def redo(self):
        self._go_back(self.undone, self.history, "The change is made again.", "There is nothing to redo.")

    def _go_back(self, source, target, done, nothing):
        """Show the last state of one list again, and keep the current one in the other list."""
        if not source:
            self.message.emit(nothing)
            return
        target.append(self.snapshot())
        self.show_state(*source.pop())
        self.changed.emit()
        self.message.emit(done)

    def undo_or_redo(self, event):
        """Do what this key asks for. Returns whether it is a key for undo or redo at all."""
        action = (self.undo if event.matches(QKeySequence.Undo) else
                  self.redo if event.matches(QKeySequence.Redo) else None)
        # Holding the keys a little too long must not run through all steps. And a desk may be in the air.
        if action and not event.isAutoRepeat() and QApplication.mouseButtons() == Qt.NoButton:
            action()
        return action is not None

    def selected(self):
        return [desk for desk in self.desks if desk.isSelected()]

    def select(self, desks):
        """Select these desks and no others."""
        for desk in self.desks:
            desk.setSelected(desk in desks)

    def move_desks(self, desks, rows, cols):
        """Move desks by this many steps, but not out of the room. On top of another desk, they go back."""
        if not desks:
            return
        places, angles = [desk.place for desk in desks], self.angles()
        if self.rearrange(desks, *room.moved(places, angles, *room.shift(places, angles, self.floor, rows, cols))):
            self.message.emit("")
        else:
            self.message.emit("There is already a desk. Nothing was moved.")

    def rotate_selected(self, degrees):
        """Turn the selected desks together around their middle."""
        desks = self.selected()
        if not desks:
            self.message.emit("Click the desks to rotate first.")
            return
        places, angles, problem = self.turned(desks, degrees)
        if not problem:
            self.rearrange(desks, places, angles)
        self.message.emit(problem)

    def turned(self, desks, degrees):
        """(places, angles, "" or why it is impossible) of these desks, turned together and pushed away from the walls."""
        places, angles = room.turned([desk.place for desk in desks], self.angles(), degrees)
        if any(needed > length + room.TOLERANCE for needed, length in zip(room.size(places, angles), self.floor)):
            return places, angles, "The room is too small to rotate these desks."
        places, angles = room.moved(places, angles, *room.shift(places, angles, self.floor))
        if not self.is_free(desks, places, angles):
            return places, angles, "There is not enough space to rotate. Move the desks away from the others first."
        return places, angles, ""

    def is_free(self, desks, places, angles):
        """Can these desks stand at these places and angles, without the others being in the way?"""
        others = [desk.place for desk in self.desks if desk not in desks]
        old_angles = self.angles()
        return all(room.is_free(place, others, angles.get(place, 0), old_angles) for place in places)

    def rearrange(self, desks, places, angles):
        """Let these desks stand at new places and angles. If other desks are in the way, they go back. Returns whether it worked."""
        possible = self.is_free(desks, places, angles)
        old = [(desk.place, desk.angle) for desk in desks]
        new = [(place, angles.get(place, 0)) for place in places] if possible else old
        if new != old:
            self.remember()
        for desk, (place, angle) in zip(desks, new):
            desk.put(place, angle)
        self.viewport().update()  # the handle moves too
        if new != old:
            self.number_desks()
            self.changed.emit()
        return possible

    def add_desk(self, place=None):
        """Add a free desk at this place, or in the first gap."""
        places = [desk.place for desk in self.desks]
        if place is None:
            place = room.free_place(places, self.floor, self.angles())
            if place is None:
                self.message.emit("The room is full. Make it larger or move some desks.")
                return
        else:
            place = tuple(max(0, min(n, length - room.DESK)) for n, length in zip(place, self.floor))
            if not room.is_free(place, places, 0, self.angles()):
                self.message.emit("There is not enough space for a desk.")
                return
        self.remember()
        desk = self.add(place)
        self.select([desk])
        self.number_desks()
        if not self.fitted:
            self.ensureVisible(desk)
        self.changed.emit()
        self.message.emit("Added a desk. Drag it to its place.")

    def remove_selected(self):
        """Remove the selected desks, but never unseat anyone without asking."""
        selected = self.selected()
        if not selected:
            self.message.emit("Click the desks to remove first.")
        elif len(selected) == len(self.desks):
            QMessageBox.warning(self, "Remove Desks", "A room needs at least one desk.")
        elif self.may_unseat([desk.student_id for desk in selected if desk.student_id]):
            self.change(self.floor, {desk.place: desk.student_id for desk in self.desks if desk not in selected},
                        self.angles())
            self.message.emit("Removed 1 desk." if len(selected) == 1 else f"Removed {len(selected)} desks.")

    def set_floor(self, floor):
        """Give the room this size. The desks move only if they would stand outside."""
        if floor == self.floor:
            return
        desks, angles = self.state(), self.angles()
        needed = room.size(desks, angles)
        if any(length > new + room.TOLERANCE for length, new in zip(needed, floor)):
            depth, width = (room.whole_desks(length) // room.DESK for length in needed)
            self.message.emit(f"The desks need a room at least {width} desks wide and {depth} deep.")
            self.floor_changed.emit()  # the size boxes show the old size again
            return
        places, angles = room.moved(list(desks), angles, *room.shift(list(desks), angles, floor))
        self.change(floor, dict(zip(places, desks.values())), angles)
        self.message.emit("")

    def use_places(self, floor, places, angles):
        """Furnish the room anew. The student at the first desk gets the first new one, and so on."""
        places = sorted(places)
        seated = [student_id for _, student_id in sorted(self.state().items(), key=lambda desk: desk[0])]
        desks = dict.fromkeys(places)
        desks.update(zip(places, seated))
        without_desk = [student_id for student_id in seated[len(places):] if student_id]
        for place in places:
            if without_desk and desks[place] is None:
                desks[place] = without_desk.pop(0)
        if self.may_unseat(without_desk):
            self.change(floor, desks, angles)
            self.message.emit("The room is furnished anew.")

    def may_unseat(self, student_ids):
        """May these students lose their seat?"""
        if not student_ids:
            return True
        names = [self.students[student_id].get_full_name() for student_id in student_ids]
        shown = "\n".join(f"• {name}" for name in names[:10])
        more = f"\n... and {len(names) - 10} more" if len(names) > 10 else ""
        reply = QMessageBox.question(
            self, "Fewer Desks",
            f"These students lose their seat:\n\n{shown}{more}\n\nThey stay in the class. Continue?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        return reply == QMessageBox.Yes

    # --- the handle to turn desks ---

    def handle(self):
        """The RotateHandle at the selected desks. None without any, and while they are moved."""
        desks = self.selected() if self.moving_desks else []
        if not desks or self.desks_in_the_air():
            return None
        places = [desk.place for desk in desks]
        top, left, bottom, right = room.box(places, self.angles())
        box = QRectF(left * STEP, top * STEP, (right - left) * STEP, (bottom - top) * STEP)
        visible = self.mapToScene(self.viewport().rect()).boundingRect()
        return RotateHandle.at(self.middle_of(places), box, visible, self.zoom())

    @staticmethod
    def middle_of(places):
        """The point in the scene around which room.turned() turns these desks."""
        row, col = (sum(numbers) / len(places) + room.DESK / 2 for numbers in zip(*places))
        return QPointF(col * STEP, row * STEP)

    def is_on_handle(self, position):
        handle = self.handle()
        return bool(handle) and handle.is_hit(self.mapToScene(position))

    def start_turning(self, position):
        handle = self.handle()
        start = direction(handle.middle, self.mapToScene(position))
        if start is not None:
            self.turning = Turning(handle, self.selected(), start)
            self.viewport().setCursor(Qt.ClosedHandCursor)

    def turn_to(self, position):
        """Show the desks as they would stand if the mouse button was released here. Nothing is changed yet."""
        turning = self.turning
        now = direction(turning.centre, self.mapToScene(position))
        degrees = turning.degrees if now is None else room.nearest_turn(now - turning.start)
        if degrees == turning.degrees:
            return
        turning.degrees, turning.has_turned = degrees, True
        places, angles, turning.problem = self.turned(turning.desks, degrees)
        for desk, place in zip(turning.desks, places):
            desk.show_at(place, angles.get(place, 0))
        turning.handle.middle = self.middle_of(places)
        self.message.emit(turning.problem or f"Rotate {'left' if degrees < 0 else 'right'} by {abs(degrees)}°")
        self.viewport().update()

    def stop_turning(self):
        """The desks go back to where they were. Returns what was known about the turning, or None."""
        turning, self.turning = self.turning, None
        if turning:
            for desk in turning.desks:
                desk.put(desk.place, desk.angle)
            self.viewport().unsetCursor()
            self.viewport().update()
            self.message.emit("")
        return turning

    def finish_turning(self, event):
        """The mouse button was released."""
        self.turn_to(event.pos())
        turning = self.stop_turning()
        if turning.degrees:
            self.rotate_selected(turning.degrees)
        elif not turning.has_turned:
            if self.itemAt(event.pos()):  # the handle can cover a desk: a click is for that one
                super().mousePressEvent(QMouseEvent(QEvent.MouseButtonPress, event.localPos(), event.screenPos(),
                                                    Qt.LeftButton, Qt.LeftButton, event.modifiers()))
                super().mouseReleaseEvent(event)
            else:
                self.message.emit("Drag the round arrow to rotate the selected desks.")

    # --- mouse and keyboard ---

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        if self.moving_desks:
            self.stop_turning()
            if self.is_on_handle(event.pos()):
                self.start_turning(event.pos())
            else:
                super().mousePressEvent(event)
        else:
            self.pressed = self.itemAt(event.pos()), event.pos()

    def mouseMoveEvent(self, event):
        """With the button held down, moving the mouse a little starts to drag the student."""
        if not event.buttons() & Qt.LeftButton:
            self.pressed = None  # let go over a message box, for example
            self.stop_turning()
            if self.moving_desks:
                self.viewport().setCursor(Qt.OpenHandCursor if self.is_on_handle(event.pos()) else Qt.ArrowCursor)
        if self.turning:
            self.turn_to(event.pos())
            return
        if self.pressed:
            desk, position = self.pressed
            if (desk and desk.student_id
                    and (event.pos() - position).manhattanLength() >= QApplication.startDragDistance()):
                self.pressed = None  # a drag is not a click
                drag_student(self.viewport(), desk.student_id)
                return
        super().mouseMoveEvent(event)
        if self.moving_desks and self.is_handle_shown != bool(self.handle()):
            self.viewport().update()  # it disappears while the desks are moved

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        if self.turning:
            self.finish_turning(event)
        elif self.moving_desks:
            super().mouseReleaseEvent(event)
            self.drop_desks()
            self.viewport().update()  # the handle is there again, also if no desk has moved in the end
        elif self.pressed:
            (desk, _), self.pressed = self.pressed, None
            if self.itemAt(event.pos()) is desk:
                if desk:
                    self.seat_clicked.emit(*desk.place)
                else:
                    self.floor_clicked.emit()

    def focusOutEvent(self, event):
        """A message box or another window can appear while the button is down, and takes the release of the button."""
        super().focusOutEvent(event)
        self.pressed = None
        self.stop_turning()
        if self.scene().mouseGrabberItem():
            # Qt forgets where the drag began only when the button is released. The next drag would start from there.
            super().mouseReleaseEvent(QMouseEvent(QEvent.MouseButtonRelease, QPointF(), Qt.LeftButton, Qt.NoButton,
                                                  Qt.NoModifier))
        for desk in self.desks_in_the_air():
            desk.put(desk.place, desk.angle)
        self.viewport().update()

    def desks_in_the_air(self):
        return [desk for desk in self.desks if desk.is_in_the_air()]

    def drop_desks(self):
        """Qt moves the desks while the mouse button is down. Afterwards they snap into place."""
        moved = self.desks_in_the_air()
        if moved:
            position, (row, col) = moved[0].pos(), moved[0].place  # all of them were moved equally far
            self.move_desks(moved, position.y() / STEP - row, position.x() / STEP - col)

    def mouseDoubleClickEvent(self, event):
        """On a desk: select its whole island. On the floor: add a desk."""
        if event.button() != Qt.LeftButton or not self.moving_desks:
            return
        if self.is_on_handle(event.pos()):  # grabbed again at once
            self.start_turning(event.pos())
            return
        clicked = self.itemAt(event.pos())
        if clicked is None:
            position = self.mapToScene(event.pos())
            self.add_desk((math.floor(position.y() / STEP - room.DESK / 2 + 0.5),
                           math.floor(position.x() / STEP - room.DESK / 2 + 0.5)))
            return
        island, angles = [clicked], self.angles()
        for desk in island:  # grows while it is searched
            island += [other for other in self.desks if other not in island and
                       room.touches(desk.place, other.place, angles)]
        self.select(island)

    def keyPressEvent(self, event):
        if QApplication.mouseButtons() != Qt.NoButton:
            return  # a desk may be in the air: a question now would keep Qt from noticing where it is dropped
        if self.undo_or_redo(event):
            return
        if not self.moving_desks:
            super().keyPressEvent(event)
        elif event.key() in ARROWS:
            desks, (rows, cols) = self.selected(), ARROWS[event.key()]
            step = room.FINE_STEP if all(desk.angle for desk in desks) else 1
            self.with_held_key(event, lambda: self.move_desks(desks, rows * step, cols * step))
        elif event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.remove_selected()
        elif event.key() == Qt.Key_R and event.modifiers() in (Qt.NoModifier, Qt.ShiftModifier):
            degrees = -room.TURN if event.modifiers() == Qt.ShiftModifier else room.TURN
            self.with_held_key(event, lambda: self.rotate_selected(degrees))
        elif event.matches(QKeySequence.SelectAll):
            self.select(self.desks)
        else:
            super().keyPressEvent(event)

    def with_held_key(self, event, action):
        """Run the action of a key. While the key is held down, all its repetitions are one step for "Undo"."""
        before = self.history[-1] if self.history else None
        action()
        last = self.history[-1] if self.history else None
        if last is before:
            return
        if event.isAutoRepeat() and before is not None and before is self.key_entry:
            self.history.pop()
        else:
            self.key_entry = last

    # --- students that are dragged here, and the menu ---

    def dragEnterEvent(self, event):
        """Accept only students. Text or files from other programs are ignored."""
        if event.mimeData().hasFormat(STUDENT_DRAG):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat(STUDENT_DRAG) and self.itemAt(event.pos()):
            event.acceptProposedAction()
        else:
            event.ignore()  # the mouse pointer shows that nothing can be dropped here

    def dragLeaveEvent(self, event):
        pass

    def dropEvent(self, event):
        student_id = bytes(event.mimeData().data(STUDENT_DRAG)).decode("utf-8")
        desk = self.itemAt(event.pos())
        if student_id and desk:
            event.acceptProposedAction()
            self.student_dropped.emit(student_id, *desk.place)
        else:
            event.ignore()

    def contextMenuEvent(self, event):
        desk = self.itemAt(event.pos())
        if not desk or not desk.student_id or QApplication.mouseButtons() & Qt.LeftButton:
            return
        place = desk.place
        menu = QMenu(self)
        remove_action = menu.addAction("Remove from Seating Plan")
        chosen = menu.exec_(event.globalPos())
        menu.deleteLater()
        if chosen == remove_action:
            self.remove_requested.emit(*place)
