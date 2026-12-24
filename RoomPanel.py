import logging

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QButtonGroup, QComboBox, QHBoxLayout, QInputDialog, QLabel, QMessageBox, QPushButton,
                             QSizePolicy, QSlider, QSpinBox, QVBoxLayout, QWidget)

import class_storage
import room
from RoomView import MAX_ZOOM, MIN_ZOOM, ZOOM_STEP, RoomView

STUDENTS_HELP = "Drag a student to another seat, or click a student and then a seat. Ctrl + mouse wheel zooms."
DESKS_HELP = ("Drag a desk to move it. Double-click a desk to select its whole island, or drag a frame around several desks. "
              "Double-click the floor to add a desk. Drag the round arrow at selected desks to rotate them. Students stay at their desk.")


class RoomPanel(QWidget):
    """The canvas with the buttons that belong to it: what dragging moves, the tools for desks, undo, redo and zoom."""
    mode_changed = pyqtSignal()

    def __init__(self, students, get_folder):
        """students: see RoomView. get_folder: returns the folder of the class itself, which is not offered for copying."""
        super().__init__()
        self.get_folder = get_folder
        self.view = RoomView(students)
        self.students_button = QPushButton("Students")
        self.desks_button = QPushButton("Desks")
        self.desk_tools = QWidget()  # only visible while desks are moved
        self.width_spinbox = QSpinBox()
        self.depth_spinbox = QSpinBox()
        self.layout_box = QComboBox()
        self.rows_spinbox = QSpinBox()
        self.cols_spinbox = QSpinBox()
        self.zoom_slider = QSlider(Qt.Horizontal)
        self.zoom_label = QLabel()
        self.help_label = QLabel()
        self.message_label = QLabel()
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 0, 0, 0)

        top = QHBoxLayout()
        top.addWidget(QLabel("Move:"))
        group = QButtonGroup(self)  # exactly one of them is pressed
        for button, moving_desks in ((self.students_button, False), (self.desks_button, True)):
            button.setCheckable(True)
            button.setStyleSheet("QPushButton:checked { background-color: #007acc; color: white; font-weight: bold; }")
            group.addButton(button)
            top.addWidget(button)
        self.students_button.setChecked(True)
        self.desks_button.toggled.connect(self.set_moving_desks)
        # Otherwise the button keeps the focus, and an arrow key would press the one next to it.
        self.students_button.clicked.connect(lambda: self.view.setFocus())
        for text, action, keys in (("Undo", self.view.undo, "Ctrl+Z"), ("Redo", self.view.redo, "Ctrl+Y")):
            button = self._button(text, action)
            button.setToolTip(keys)
            top.addWidget(button)
        top.addStretch()
        layout.addLayout(top)

        self.setup_desk_tools()
        layout.addWidget(self.desk_tools)
        self.help_label.setWordWrap(True)
        self.help_label.setText(STUDENTS_HELP)
        layout.addWidget(self.help_label)
        layout.addWidget(self.view, 1)

        self.message_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)  # a long one must not widen the window
        layout.addWidget(self.message_label)

        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(QLabel("Zoom:"))
        zoom_out, zoom_in = (self._button(text, lambda factor=factor: self.view.set_zoom(self.view.zoom() * factor))
                             for text, factor in (("−", 1 / ZOOM_STEP), ("+", ZOOM_STEP)))
        for button in (zoom_out, zoom_in):
            button.setFixedWidth(30)
        self.zoom_slider.setRange(round(MIN_ZOOM * 100), MAX_ZOOM * 100)
        self.zoom_slider.setFixedWidth(110)
        self.zoom_slider.setFocusPolicy(Qt.NoFocus)  # the keys belong to the desks
        self.zoom_slider.valueChanged.connect(lambda percent: self.view.set_zoom(percent / 100))
        self.zoom_label.setFixedWidth(40)
        for widget in (zoom_out, self.zoom_slider, zoom_in, self.zoom_label):
            bottom.addWidget(widget)
        bottom.addWidget(self._button("Whole Class", self.view.show_whole_class))
        layout.addLayout(bottom)

        self.view.zoom_changed.connect(self.show_zoom)
        self.view.message.connect(self.message_label.setText)
        self.view.floor_changed.connect(self.show_floor)
        self.show_zoom(self.view.zoom())

    def setup_desk_tools(self):
        tools = QVBoxLayout(self.desk_tools)
        tools.setContentsMargins(0, 0, 0, 0)

        first = QHBoxLayout()
        for text, action in (("Add Desk", lambda: self.view.add_desk()),
                             ("Remove Desks", self.view.remove_selected),
                             ("Rotate Left", lambda: self.view.rotate_selected(-room.TURN)),
                             ("Rotate Right", lambda: self.view.rotate_selected(room.TURN))):
            first.addWidget(self._button(text, action))
        first.addStretch()
        tools.addLayout(first)

        second = QHBoxLayout()
        second.addWidget(QLabel("Room size in desks:"))
        for text, box in (("Width:", self.width_spinbox), ("Depth:", self.depth_spinbox)):
            second.addWidget(QLabel(text))
            box.setRange(1, room.MAX_SIZE // room.DESK)
            box.setKeyboardTracking(False)  # typing "12" counts when it is finished, not already at the "1"
            box.valueChanged.connect(self.set_floor)
            second.addWidget(box)
        second.addStretch()
        second.addWidget(self._button("Copy From Another Class", self.copy_room))
        tools.addLayout(second)

        third = QHBoxLayout()  # three rows, so that the window fits into half a screen
        third.addWidget(QLabel("Start from:"))
        self.layout_box.addItems(room.LAYOUTS)
        third.addWidget(self.layout_box)
        for text, box in (("Rows:", self.rows_spinbox), ("Columns:", self.cols_spinbox)):
            third.addWidget(QLabel(text))
            box.setRange(class_storage.MIN_GRID_SIZE, class_storage.MAX_GRID_SIZE)
            third.addWidget(box)
        third.addWidget(self._button("Use This Layout", self.use_layout))
        third.addStretch()
        tools.addLayout(third)
        self.desk_tools.hide()

    def _button(self, text, action):
        def clicked():  # takes no "checked", which Qt would send along
            action()
            self.view.setFocus()  # the keys belong to the desks again

        button = QPushButton(text)
        button.clicked.connect(clicked)
        return button

    def show_room(self, floor, desks, angles):
        """Show the room of a class that was just opened, see RoomView.show_state()."""
        self.view.show_state(floor, desks, angles)
        depth, width = room.size(desks, angles)
        self.rows_spinbox.setValue(int(depth) // room.DESK)
        self.cols_spinbox.setValue(int(width) // room.DESK)

    def set_moving_desks(self, moving_desks):
        self.desk_tools.setVisible(moving_desks)
        self.help_label.setText(DESKS_HELP if moving_desks else STUDENTS_HELP)
        self.view.set_moving_desks(moving_desks)
        if moving_desks:
            self.view.setFocus()
        self.mode_changed.emit()

    def show_zoom(self, zoom):
        """Show the zoom next to the slider, without triggering a change."""
        self.zoom_slider.blockSignals(True)
        self.zoom_slider.setValue(round(zoom * 100))
        self.zoom_slider.blockSignals(False)
        self.zoom_label.setText(f"{round(zoom * 100)}%")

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
                   if folder != self.get_folder()}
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
