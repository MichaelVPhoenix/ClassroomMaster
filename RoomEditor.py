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

    def __init__(self, place, student_id, name):
        super().__init__()
        self.student_id = student_id  # None for a free desk
        self.name = name
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable)
        self.put(place)

    def put(self, place):
        """Let the desk stand at this (row, col)."""
        self.place = place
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
            area = QRect(8, 8, room.DESK * STEP_WIDTH - 16, room.DESK * STEP_HEIGHT - 16)
            set_fitting_font(painter, self.name, area, fonts)
            painter.setPen(Qt.black)
            painter.drawText(area, Qt.AlignCenter | Qt.TextWordWrap, self.name)


class RoomView(QGraphicsView):
    """The floor of the room. The desks can be moved here, and every change can be undone."""
    message = pyqtSignal(str)
    floor_changed = pyqtSignal()

    def __init__(self, floor, desks, names):
        """floor: (depth, width) of the room, see room.py. names: {student_id: name}

        desks: {(row, col): student ID, or None for a free desk}
        """
        super().__init__()
        self.names = names
        self.desks = []  # DeskItem
        self.floor = floor
        self.history = []  # (floor, what state() returned) before each change
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)  # the room always fits into the window
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.show_state(floor, desks)

    # --- what is shown ---

    def state(self):
        """{(row, col): student ID or None} of all desks as they stand now."""
        return {desk.place: desk.student_id for desk in self.desks}

    def show_state(self, floor, desks):
        """Show this floor and these desks instead of the ones that are there."""
        self.floor = floor
        for desk in self.desks:
            self.scene().removeItem(desk)
        self.desks = []
        for place, student_id in desks.items():
            self.add(place, student_id)
        self.fit()
        self.viewport().update()
        self.floor_changed.emit()

    def add(self, place, student_id=None):
        desk = DeskItem(place, student_id, self.names.get(student_id, ""))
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
        self.history.append((self.floor, self.state()))

    def change(self, floor, desks):
        """Replace the floor and all desks."""
        self.remember()
        self.show_state(floor, desks)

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
        for_rows, for_cols = zip(*(desk.place for desk in desks))
        rows = max(-min(for_rows), min(rows, self.floor[0] - room.DESK - max(for_rows)))
        cols = max(-min(for_cols), min(cols, self.floor[1] - room.DESK - max(for_cols)))
        new_places = {desk: (desk.place[0] + rows, desk.place[1] + cols) for desk in desks}
        others = [desk.place for desk in self.desks if desk not in new_places]
        if not all(room.is_free(place, others) for place in new_places.values()):
            self.message.emit("There is already a desk. Nothing was moved.")
        elif rows or cols:
            self.remember()
            for desk, place in new_places.items():
                desk.place = place
            self.message.emit("")
        for desk in desks:
            desk.put(desk.place)

    def add_desk(self, place=None):
        """Add a free desk at this place, or in the first gap."""
        places = [desk.place for desk in self.desks]
        if place is None:
            place = room.free_place(places, self.floor)
            if place is None:
                self.message.emit("The room is full. Make it larger or move some desks.")
                return
        else:
            place = tuple(max(0, min(n, length - room.DESK)) for n, length in zip(place, self.floor))
            if not room.is_free(place, places):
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
            self.change(self.floor, {desk.place: desk.student_id for desk in self.desks if desk not in selected})
            self.message.emit("Removed 1 desk." if len(selected) == 1 else f"Removed {len(selected)} desks.")

    def set_floor(self, floor):
        """Give the room this size. The desks move only if they would stand outside."""
        if floor == self.floor:
            return
        desks = self.state()
        needed = room.size(desks)
        if floor[0] < needed[0] or floor[1] < needed[1]:
            depth, width = (room.whole_desks(length) // room.DESK for length in needed)
            self.message.emit(f"The desks need a room at least {width} desks wide and {depth} deep.")
            self.floor_changed.emit()  # the size boxes show the old size again
            return
        up = max(0, max(row for row, _ in desks) + room.DESK - floor[0])
        left = max(0, max(col for _, col in desks) + room.DESK - floor[1])
        self.change(floor, {(row - up, col - left): student_id for (row, col), student_id in desks.items()})
        self.message.emit("")

    def use_places(self, floor, places):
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
            self.change(floor, desks)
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
            self.move_desks(moved, math.floor(position.y() / STEP_HEIGHT + 0.5) - row,
                            math.floor(position.x() / STEP_WIDTH + 0.5) - col)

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
        island = [clicked]
        for desk in island:  # grows while it is searched
            island += [other for other in self.desks if other not in island and room.touches(desk.place, other.place)]
        self.select(island)

    def keyPressEvent(self, event):
        if QApplication.mouseButtons() != Qt.NoButton:
            return  # a desk may be in the air: a question now would keep Qt from noticing where it is dropped
        if event.key() in ARROWS:
            self.move_desks(self.selected(), *ARROWS[event.key()])
        elif event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.remove_selected()
        elif event.matches(QKeySequence.Undo):
            self.undo()
        elif event.matches(QKeySequence.SelectAll):
            self.select(self.desks)
        else:
            super().keyPressEvent(event)


class RoomEditor(QDialog):
    """Lets the user place the desks of a class freely. Nothing changes outside until get_room() is used."""

    def __init__(self, room_size, desks, seating_arrangement, names, folder, parent=None):
        """room_size: None if it was never chosen. names: {student_id: name}

        folder: the class itself, which is not offered for copying.
        """
        super().__init__(parent)
        self.folder = folder
        self.setWindowTitle("Edit Room")
        self.resize(1000, 700)
        floor, places = room.furnished(desks, room_size)
        self.view = RoomView(floor, {place: seating_arrangement.get(desk) for place, desk in zip(places, desks)}, names)
        self.state_before = (floor, self.view.state())
        self.width_spinbox = QSpinBox()
        self.depth_spinbox = QSpinBox()
        self.layout_box = QComboBox()
        self.rows_spinbox = QSpinBox()
        self.cols_spinbox = QSpinBox()
        self.message_label = QLabel()
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        depth, width = room.size(self.view.state())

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
            box.setValue(steps // room.DESK)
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
            "Double-click the floor to add a desk. Students stay at their desk."
        )
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
        layout.addWidget(self.view, 1)

        buttons = QHBoxLayout()
        buttons.addWidget(self._button("Add Desk", lambda: self.view.add_desk()))
        buttons.addWidget(self._button("Remove Desks", self.view.remove_selected))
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
        self.view.use_places(*room.furnished(data.desks, data.room_size))

    def is_changed(self):
        return (self.view.floor, self.view.state()) != self.state_before

    def get_room(self):
        """(room size, sorted desks, {desk: student_id})"""
        desks = self.view.state()
        return self.view.floor, sorted(desks), {desk: student_id for desk, student_id in desks.items() if student_id}

    def reject(self):
        """Cancel, Escape or the X of the window: ask before changes are lost."""
        if self.is_changed():
            reply = QMessageBox.question(self, "Edit Room", "Discard the changes to the room?",
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply != QMessageBox.Yes:
                return
        super().reject()
