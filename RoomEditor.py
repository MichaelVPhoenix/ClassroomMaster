import logging
import math

from PyQt5.QtCore import QPointF, QRect, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QKeySequence, QPainter, QPen, QTransform
from PyQt5.QtWidgets import (QApplication, QComboBox, QDialog, QGraphicsItem, QGraphicsScene, QGraphicsView, QGroupBox,
                             QHBoxLayout, QInputDialog, QLabel, QMessageBox, QPushButton, QSpinBox, QVBoxLayout)

import class_storage
import room
from SeatWidget import STEP_HEIGHT, STEP_WIDTH, set_fitting_font

ARROWS = {Qt.Key_Up: (-1, 0), Qt.Key_Down: (1, 0), Qt.Key_Left: (0, -1), Qt.Key_Right: (0, 1)}


class DeskItem(QGraphicsItem):
    """One desk in the room editor, with the name of the student who sits there."""

    def __init__(self, place, angle, student_id, name):
        super().__init__()
        self.student_id = student_id  # None for a free desk
        self.name = name
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable)
        self.setTransformOriginPoint(self.boundingRect().center())
        self.put(place, angle)

    def put(self, place, angle):
        """Let the desk stand at this (row, col) and angle, see room.py."""
        self.place = place
        self.angle = angle
        self.setRotation(angle)
        self.setPos(place[1] * STEP_WIDTH, place[0] * STEP_HEIGHT)

    def boundingRect(self):
        return QRectF(0, 0, room.DESK * STEP_WIDTH, room.DESK * STEP_HEIGHT)

    def paint(self, painter, option, widget=None):
        if self.isSelected():
            border, background = "#ff6b35", "#ffe5d9"
        elif self.student_id:
            border, background = "#28a745", "#d4edda"
        else:
            border, background = "#999999", "#f9f9f9"
        painter.setPen(QPen(QColor(border), 3))
        painter.setBrush(QColor(background))
        painter.drawRoundedRect(self.boundingRect().adjusted(3, 3, -3, -3), 5, 5)
        if self.name:
            fonts = []
            for size in range(18, 8, -1):
                font = QFont()
                font.setPixelSize(size)
                fonts.append(font)
            # The name stays upright, in the part of the desk that has space for it at this angle.
            middle = self.boundingRect().center()
            painter.translate(middle)
            painter.rotate(-self.angle)
            width, height = (int(length / room.spread(self.angle)) - 16
                             for length in (room.DESK * STEP_WIDTH, room.DESK * STEP_HEIGHT))
            area = QRect(-width // 2, -height // 2, width, height)
            set_fitting_font(painter, self.name, area, fonts)
            painter.setPen(Qt.black)
            painter.drawText(area, Qt.AlignCenter | Qt.TextWordWrap, self.name)


class RoomView(QGraphicsView):
    """The floor of the room. The desks can be moved here, and every change can be undone."""
    message = pyqtSignal(str)
    floor_changed = pyqtSignal()

    def __init__(self, floor, desks, angles, names):
        """floor: (depth, width) of the room, see room.py. names: {student_id: name}

        desks: {(row, col): student ID, or None for a free desk}. angles: {(row, col): angle}
        """
        super().__init__()
        self.names = names
        self.desks = []  # DeskItem
        self.floor = floor
        self.history = []  # (floor, what state() and angles() returned) before each change
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)  # the room always fits into the window
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.show_state(floor, desks, angles)

    # --- what is shown ---

    def state(self):
        """{(row, col): student ID or None} of all desks as they stand now."""
        return {desk.place: desk.student_id for desk in self.desks}

    def angles(self):
        """{(row, col): angle} of the desks that do not stand straight."""
        return {desk.place: desk.angle for desk in self.desks if desk.angle}

    def show_state(self, floor, desks, angles):
        """Show this floor and these desks instead of the ones that are there."""
        self.floor = floor
        for desk in self.desks:
            self.scene().removeItem(desk)
        self.desks = []
        for place, student_id in desks.items():
            self.add(place, student_id, angles.get(place, 0))
        self.fit()
        self.viewport().update()
        self.floor_changed.emit()

    def add(self, place, student_id=None, angle=0):
        desk = DeskItem(place, angle, student_id, self.names.get(student_id, ""))
        self.desks.append(desk)
        self.scene().addItem(desk)
        return desk

    def floor_area(self):
        return QRectF(0, 0, self.floor[1] * STEP_WIDTH, self.floor[0] * STEP_HEIGHT)

    def fit(self):
        """Show the whole floor with a small edge."""
        area = self.floor_area().adjusted(-STEP_WIDTH / 2, -STEP_HEIGHT / 2, STEP_WIDTH / 2, STEP_HEIGHT / 2)
        self.setSceneRect(area)
        space = self.viewport().size()
        scale = min(1, space.width() / area.width(), space.height() / area.height())
        if scale > 0:
            self.setTransform(QTransform.fromScale(scale, scale))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def drawBackground(self, painter, area):
        """The floor, with lines at every step that show where a desk snaps into place."""
        painter.fillRect(area, QColor("#d9d9d9"))
        floor = self.floor_area()
        painter.fillRect(floor, Qt.white)
        painter.setPen(QPen(QColor("#ececec"), 0))
        for col in range(1, self.floor[1]):
            painter.drawLine(QPointF(col * STEP_WIDTH, 0), QPointF(col * STEP_WIDTH, floor.bottom()))
        for row in range(1, self.floor[0]):
            painter.drawLine(QPointF(0, row * STEP_HEIGHT), QPointF(floor.right(), row * STEP_HEIGHT))

    # --- changes ---

    def remember(self):
        """Call this before every change: undo() comes back to here."""
        self.history.append((self.floor, self.state(), self.angles()))

    def change(self, floor, desks, angles):
        """Replace the floor and all desks."""
        self.remember()
        self.show_state(floor, desks, angles)

    def undo(self):
        if self.history:
            self.show_state(*self.history.pop())
            self.message.emit("The last change is undone.")
        else:
            self.message.emit("There is nothing to undo.")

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
        places, angles = room.turned([desk.place for desk in desks], self.angles(), degrees)
        if any(needed > length + room.TOLERANCE for needed, length in zip(room.size(places, angles), self.floor)):
            self.message.emit("The room is too small to rotate these desks.")
        elif self.rearrange(desks, *room.moved(places, angles, *room.shift(places, angles, self.floor))):
            self.message.emit("")
        else:
            self.message.emit("There is not enough space to rotate. Move the desks away from the others first.")

    def rearrange(self, desks, places, angles):
        """Let these desks stand at new places and angles. If other desks are in the way, they go back. Returns whether it worked."""
        others = [desk.place for desk in self.desks if desk not in desks]
        old_angles = self.angles()
        possible = all(room.is_free(place, others, angles.get(place, 0), old_angles) for place in places)
        if possible:
            new = [(place, angles.get(place, 0)) for place in places]
            if new != [(desk.place, desk.angle) for desk in desks]:
                self.remember()
        else:
            new = [(desk.place, desk.angle) for desk in desks]
        for desk, (place, angle) in zip(desks, new):
            desk.put(place, angle)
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
        self.select([self.add(place)])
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
        names = [self.names[student_id] for student_id in student_ids]
        shown = "\n".join(f"• {name}" for name in names[:10])
        more = f"\n... and {len(names) - 10} more" if len(names) > 10 else ""
        reply = QMessageBox.question(
            self, "Fewer Desks",
            f"These students lose their seat:\n\n{shown}{more}\n\nThey stay in the class. Continue?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        return reply == QMessageBox.Yes

    # --- mouse and keyboard ---

    def mouseReleaseEvent(self, event):
        """Qt moves the desks while the mouse button is down. Afterwards they snap into place."""
        super().mouseReleaseEvent(event)
        moved = [desk for desk in self.desks
                 if desk.pos() != QPointF(desk.place[1] * STEP_WIDTH, desk.place[0] * STEP_HEIGHT)]
        if moved:
            position, (row, col) = moved[0].pos(), moved[0].place  # all of them were moved equally far
            self.move_desks(moved, position.y() / STEP_HEIGHT - row, position.x() / STEP_WIDTH - col)

    def mouseDoubleClickEvent(self, event):
        """On a desk: select its whole island. On the floor: add a desk."""
        if event.button() != Qt.LeftButton:
            return
        clicked = self.itemAt(event.pos())
        if clicked is None:
            position = self.mapToScene(event.pos())
            self.add_desk((math.floor(position.y() / STEP_HEIGHT - room.DESK / 2 + 0.5),
                           math.floor(position.x() / STEP_WIDTH - room.DESK / 2 + 0.5)))
            return
        island, angles = [clicked], self.angles()
        for desk in island:  # grows while it is searched
            island += [other for other in self.desks if other not in island and
                       room.touches(desk.place, other.place, angles)]
        self.select(island)

    def keyPressEvent(self, event):
        if QApplication.mouseButtons() != Qt.NoButton:
            return  # a desk may be in the air: a question now would keep Qt from noticing where it is dropped
        if event.key() in ARROWS:
            desks, (rows, cols) = self.selected(), ARROWS[event.key()]
            step = room.FINE_STEP if all(desk.angle for desk in desks) else 1
            self.move_desks(desks, rows * step, cols * step)
        elif event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.remove_selected()
        elif event.key() == Qt.Key_R and event.modifiers() in (Qt.NoModifier, Qt.ShiftModifier):
            self.rotate_selected(-room.TURN if event.modifiers() == Qt.ShiftModifier else room.TURN)
        elif event.matches(QKeySequence.Undo):
            self.undo()
        elif event.matches(QKeySequence.SelectAll):
            self.select(self.desks)
        else:
            super().keyPressEvent(event)


class RoomEditor(QDialog):
    """Lets the user place the desks of a class freely. Nothing changes outside until get_room() is used."""

    def __init__(self, room_size, desks, angles, seating_arrangement, names, folder, parent=None):
        """room_size: None if it was never chosen. angles: {desk: angle}. names: {student_id: name}

        folder: the class itself, which is not offered for copying.
        """
        super().__init__(parent)
        self.folder = folder
        self.setWindowTitle("Edit Room")
        self.resize(1000, 700)
        floor, places, angles = room.furnished(desks, room_size, angles)
        students = {place: seating_arrangement.get(desk) for place, desk in zip(places, desks)}
        self.view = RoomView(floor, students, angles, names)
        self.state_before = self.view.floor, self.view.state(), self.view.angles()
        self.width_spinbox = QSpinBox()
        self.depth_spinbox = QSpinBox()
        self.layout_box = QComboBox()
        self.rows_spinbox = QSpinBox()
        self.cols_spinbox = QSpinBox()
        self.message_label = QLabel()
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        depth, width = room.size(self.view.state(), self.view.angles())

        size_group = QGroupBox("Room Size (in Desks)")
        size_layout = QHBoxLayout(size_group)
        for text, box in (("Width:", self.width_spinbox), ("Depth:", self.depth_spinbox)):
            size_layout.addWidget(QLabel(text))
            box.setRange(1, room.MAX_SIZE // room.DESK)
            box.setKeyboardTracking(False)  # typing "12" counts when it is finished, not already at the "1"
            size_layout.addWidget(box)
        self.show_floor()
        for box in (self.width_spinbox, self.depth_spinbox):
            box.valueChanged.connect(self.set_floor)
        self.view.floor_changed.connect(self.show_floor)

        layouts_group = QGroupBox("Start From")
        layouts_layout = QHBoxLayout(layouts_group)
        self.layout_box.addItems(room.LAYOUTS)
        layouts_layout.addWidget(self.layout_box)
        for text, box, steps in (("Rows:", self.rows_spinbox, depth), ("Columns:", self.cols_spinbox, width)):
            layouts_layout.addWidget(QLabel(text))
            box.setRange(class_storage.MIN_GRID_SIZE, class_storage.MAX_GRID_SIZE)
            box.setValue(int(steps) // room.DESK)
            layouts_layout.addWidget(box)
        layouts_layout.addWidget(self._button("Use This Layout", self.use_layout))
        layouts_layout.addStretch()
        layouts_layout.addWidget(self._button("Copy From Another Class", self.copy_room))
        top = QHBoxLayout()
        top.addWidget(size_group)
        top.addWidget(layouts_group, 1)
        layout.addLayout(top)

        help_label = QLabel(
            "Drag a desk to move it. Double-click a desk to select its whole island, or drag a frame around several desks. "
            "Double-click the floor to add a desk. Press R or Shift+R to rotate the selected desks. Students stay at their desk."
        )
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
        layout.addWidget(self.view, 1)

        buttons = QHBoxLayout()
        buttons.addWidget(self._button("Add Desk", lambda: self.view.add_desk()))
        buttons.addWidget(self._button("Remove Desks", self.view.remove_selected))
        buttons.addWidget(self._button("Rotate Left", lambda: self.view.rotate_selected(-room.TURN)))
        buttons.addWidget(self._button("Rotate Right", lambda: self.view.rotate_selected(room.TURN)))
        buttons.addWidget(self._button("Undo", self.view.undo))
        buttons.addWidget(self.message_label, 1)
        buttons.addWidget(self._button("Done", self.accept))
        buttons.addWidget(self._button("Cancel", self.reject))
        layout.addLayout(buttons)

        self.view.message.connect(self.message_label.setText)
        self.view.setFocus()

    def _button(self, text, action):
        def clicked():  # takes no "checked", which Qt would send along
            action()
            self.view.setFocus()  # the keys belong to the desks again

        button = QPushButton(text)
        button.setAutoDefault(False)  # Enter must not press it, for example after typing the number of rows
        button.clicked.connect(clicked)
        return button

    def show_floor(self):
        """Show the size of the room in the boxes, without triggering a change."""
        for box, length in ((self.depth_spinbox, self.view.floor[0]), (self.width_spinbox, self.view.floor[1])):
            box.blockSignals(True)
            box.setValue(length // room.DESK)
            box.blockSignals(False)

    def set_floor(self):
        """A size box has a new value."""
        self.view.set_floor((self.depth_spinbox.value() * room.DESK, self.width_spinbox.value() * room.DESK))

    def use_layout(self):
        """Put new desks into the middle of the room. It gets larger if they need more space."""
        desks = room.LAYOUTS[self.layout_box.currentText()](self.rows_spinbox.value(), self.cols_spinbox.value())
        self.view.use_places(*room.centred(desks, self.view.floor))

    def copy_room(self):
        """Take over the room of another class, but not its students."""
        classes = {label: folder for label, folder in class_storage.saved_classes_by_label().items()
                   if folder != self.folder}
        if not classes:
            QMessageBox.information(self, "Copy From Another Class", "There is no other class.")
            return
        label, ok = QInputDialog.getItem(self, "Copy From Another Class", "Copy the room of this class:",
                                         list(classes), 0, False)
        if not ok or label not in classes:
            return
        try:
            data = class_storage.load(classes[label])
        except Exception as e:
            logging.error(f"Copying the room of {classes[label]} failed", exc_info=True)
            QMessageBox.warning(self, "Copy From Another Class", f"The class '{label}' cannot be read:\n\n{e}")
            return
        self.view.use_places(*room.furnished(data.desks, data.room_size, data.angles))

    def is_changed(self):
        return (self.view.floor, self.view.state(), self.view.angles()) != self.state_before

    def get_room(self):
        """(room size, sorted desks, {desk: angle}, {desk: student_id})"""
        desks = self.view.state()
        students = {desk: student_id for desk, student_id in desks.items() if student_id}
        return self.view.floor, sorted(desks), self.view.angles(), students

    def reject(self):
        """Cancel, Escape or the X of the window: ask before changes are lost."""
        if self.is_changed():
            reply = QMessageBox.question(self, "Edit Room", "Discard the changes to the room?",
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply != QMessageBox.Yes:
                return
        super().reject()
