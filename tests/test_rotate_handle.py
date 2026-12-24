"""The round arrow with which the user turns the selected desks."""
import pytest
from PyQt5.QtCore import QEvent, QObject, QPointF, QRectF, Qt
from PyQt5.QtGui import QFocusEvent, QImage, QMouseEvent, QPainter, QRegion, QTransform
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

import room
from DeskItem import STEP
from RotateHandle import RotateHandle, direction
from conftest import reopen, seats_on_disk, seats_on_screen
from test_room_view import drag, mouse, press, show, wheel


@pytest.fixture
def desks_of(open_tab):
    """Open a class with these rows and columns to move its desks. The desks stand at (4, 4) and following."""
    def _open(rows=2, cols=2, **kwargs):
        tab = open_tab("A", rows=rows, cols=cols, **{"students": 2, "room_size": [16, 16], **kwargs})
        show(tab)
        press(tab, "Desks")
        view = tab.view
        view.change(view.floor, {(row + 4, col + 4): student for (row, col), student in view.state().items()}, {})
        view.history.clear()
        return tab
    return _open


def send(view, kind, point, held=Qt.LeftButton, modifiers=Qt.NoModifier):
    """A mouse event at this point of the scene."""
    position = QPointF(view.mapFromScene(point))
    button = Qt.NoButton if kind == QEvent.MouseMove else Qt.LeftButton
    QApplication.sendEvent(view.viewport(), QMouseEvent(
        kind, position, QPointF(view.viewport().mapToGlobal(position.toPoint())), button, held, modifiers))


def handle_at(handle, degrees=0):
    """Where the arrow is after turning it this far."""
    return QTransform().translate(handle.middle.x(), handle.middle.y()).rotate(degrees).map(QPointF(0, -handle.arm))


def grab(view, *degrees):
    """Take the handle and turn it to these angles one after the other. The button stays down."""
    handle = view.handle()
    send(view, QEvent.MouseButtonPress, handle_at(handle))
    for angle in degrees:
        send(view, QEvent.MouseMove, handle_at(handle, angle))
    return handle


def turn(view, *degrees):
    handle = grab(view, *degrees)
    send(view, QEvent.MouseButtonRelease, handle_at(handle, degrees[-1] if degrees else 0), Qt.NoButton)


# --- where it is -----------------------------------------------------------

def test_only_selected_desks_have_a_handle(desks_of):
    tab = desks_of()
    view = tab.view
    assert view.handle() is None
    view.select(view.desks)
    handle = view.handle()
    assert handle.middle == QPointF(6 * STEP, 6 * STEP) and handle.arm > 2 * STEP  # above the desks
    assert handle.frame == QRectF(-2 * STEP, -2 * STEP, 4 * STEP, 4 * STEP)
    press(tab, "Students")
    assert view.handle() is None


@pytest.mark.parametrize("top, bottom, side", [(100, 200, "above"), (10, 200, "below"), (10, 390, "on the desks"),
                                               (-400, 420, "above, out of sight"), (500, 600, "above, out of sight")])
def test_handle_stays_in_the_visible_part(top, bottom, side):
    box, area = QRectF(100, top, 100, bottom - top), QRectF(0, 0, 400, 400)
    handle = RotateHandle.at(box.center(), box, area, 1)
    y = box.center().y() - handle.arm
    assert y == {"above": top - 24, "below": bottom + 24, "on the desks": 10, "above, out of sight": top - 24}[side]


@pytest.mark.parametrize("zoom", [0.3, 1, 3])
def test_handle_is_equally_large_at_every_zoom(zoom):
    handle = RotateHandle.at(QPointF(0, 0), QRectF(-50, -50, 100, 100), QRectF(-999, -999, 1999, 1999), zoom)
    top = -50 - 24 / zoom
    assert -handle.arm == pytest.approx(top)
    assert handle.is_hit(QPointF(12 / zoom, top)) and not handle.is_hit(QPointF(14 / zoom, top))


def test_handle_is_visible_after_scrolling(desks_of):
    view = desks_of(rows=1, cols=1, students=1).view
    view.select(view.desks)
    view.set_zoom(2)
    view.centerOn(view.desks[0])
    checked = 0
    for value in range(view.verticalScrollBar().minimum(), view.verticalScrollBar().maximum(), 20):
        view.verticalScrollBar().setValue(value)
        visible = view.mapToScene(view.viewport().rect()).boundingRect()
        handle = view.handle()
        if visible.contains(view.desks[0].sceneBoundingRect()):
            assert visible.contains(handle_at(handle)), value
            checked += 1
    assert checked


def test_direction():
    centre = QPointF(10, 10)
    assert [direction(centre, QPointF(*point)) for point in ((10, 0), (20, 10), (10, 20), (0, 10))] == [0, 90, 180, -90]
    assert direction(centre, QPointF(11, 12)) is None


@pytest.mark.parametrize("degrees, turn", [(7, 0), (8, 15), (-8, -15), (52, 45), (-53, -60), (179, -180), (-179, -180),
                                           (350, -15), (-350, 15)])
def test_nearest_turn(degrees, turn):
    assert room.nearest_turn(degrees) == turn


# --- turning ---------------------------------------------------------------

def test_island_is_turned_in_steps_of_15_degrees(desks_of):
    tab = desks_of()
    view = tab.view
    view.select(view.desks)
    before = view.get_room()
    turn(view, 10, 20, 47)
    assert set(view.angles().values()) == {45} and len(view.angles()) == 4 and len(view.history) == 1
    assert seats_on_screen(tab) == seats_on_disk("A") and set(seats_on_disk("A").values()) == {"s0", "s1"}
    assert reopen("A").view.angles() == view.angles()
    assert len(view.selected()) == 4  # so the handle is there for more
    view.undo()
    assert view.get_room() == before


@pytest.mark.parametrize("degrees", [15, -30, 90, 180, -165])
def test_handle_does_the_same_as_the_buttons(desks_of, degrees):
    view = desks_of(rows=2, cols=3).view
    view.select(view.desks)
    view.rotate_selected(degrees)
    by_button = view.get_room()
    view.undo()
    view.select(view.desks)
    turn(view, degrees / 2, degrees)
    assert view.get_room() == by_button


def test_nothing_is_changed_before_the_button_is_released(desks_of, monkeypatch):
    tab = desks_of()
    view, messages, saved = tab.view, [], []
    view.select(view.desks)
    view.message.connect(messages.append)
    monkeypatch.setattr(tab, "save_class_data", lambda: saved.append(1) or True)
    before = view.snapshot()
    handle = grab(view, 31)
    assert {desk.shown_angle for desk in view.desks} == {30} and {desk.rotation() for desk in view.desks} == {30}
    assert view.snapshot() == before and view.history == [] and saved == []
    assert messages[-1] == "Rotate right by 30°"
    send(view, QEvent.MouseMove, handle_at(handle, -16))
    send(view, QEvent.MouseButtonRelease, handle_at(handle, -16), Qt.NoButton)
    assert len(view.history) == 1 and saved


def test_turning_back_to_the_start_changes_nothing(desks_of):
    view = desks_of().view
    view.select(view.desks)
    before = view.snapshot()
    turn(view, 60, 3)
    assert view.snapshot() == before and view.history == [] and not view.desks_in_the_air() and len(view.selected()) == 4


def test_single_desk_turns_on_its_place(desks_of):
    view = desks_of(rows=1, cols=1, students=1).view
    view.select(view.desks)
    turn(view, 30)
    assert view.angles() == {(4, 4): 30}
    turn(view, 60)
    assert view.angles() == {} and len(view.history) == 2  # 90 degrees look like 0


def test_desks_without_space_go_back(desks_of):
    view = desks_of(rows=1, cols=3).view
    messages = []
    view.message.connect(messages.append)
    view.select([view.desk_at((4, 6))])
    before = view.snapshot()
    handle = grab(view, 45)
    assert view.turning.problem == messages[-1] and "not enough space" in messages[-1]
    send(view, QEvent.MouseButtonRelease, handle_at(handle, 45), Qt.NoButton)
    assert view.snapshot() == before and view.history == [] and "not enough space" in messages[-1]
    assert not view.desks_in_the_air() and view.desk_at((4, 6)).rotation() == 0


def test_desks_at_the_wall_are_shown_where_they_will_stand(desks_of):
    view = desks_of(rows=1, cols=4, room_size=[6, 12]).view
    view.move_desks(view.desks, -4, 0)
    view.select(view.desks)
    handle = grab(view, 30)
    shown = [(desk.pos().y() / STEP, desk.pos().x() / STEP) for desk in view.desks]
    assert view.turning.problem == "" and view.turning.handle.middle.y() > STEP  # pushed away from the wall
    send(view, QEvent.MouseButtonRelease, handle_at(handle, 30), Qt.NoButton)
    assert set(view.angles().values()) == {30}
    for (row, col), desk in zip(shown, view.desks):
        assert desk.place == pytest.approx((row, col), abs=0.01)


# --- clicks and interruptions ----------------------------------------------

def test_click_on_the_handle_selects_a_desk_under_it(desks_of):
    view = desks_of(rows=2, cols=1, room_size=[50, 50]).view
    view.set_zoom(0.4)  # the handle covers the desk above
    view.select([view.desk_at((6, 4))])
    assert view.itemAt(view.mapFromScene(handle_at(view.handle()))) is view.desk_at((4, 4))
    turn(view)
    assert view.selected() == [view.desk_at((4, 4))] and view.history == []


def test_click_on_the_handle_above_the_floor_keeps_the_selection(desks_of):
    view, messages = desks_of().view, []
    view.message.connect(messages.append)
    view.select(view.desks)
    turn(view)
    assert len(view.selected()) == 4 and view.history == [] and messages[-1].startswith("Drag the round arrow")


def test_double_click_on_the_handle_adds_no_desk(desks_of):
    view = desks_of().view
    view.select(view.desks)
    turn(view)
    handle = view.handle()
    send(view, QEvent.MouseButtonDblClick, handle_at(handle))
    send(view, QEvent.MouseMove, handle_at(handle, 30))
    send(view, QEvent.MouseButtonRelease, handle_at(handle, 30), Qt.NoButton)
    assert len(view.desks) == 4 and set(view.angles().values()) == {30}


def test_box_that_appears_while_turning_cancels_it(desks_of):
    view = desks_of().view
    view.select(view.desks)
    before = view.snapshot()
    handle = grab(view, 45)
    QApplication.sendEvent(view, QFocusEvent(QEvent.FocusOut))
    assert view.turning is None and not view.desks_in_the_air()
    send(view, QEvent.MouseMove, handle_at(handle, 90))
    send(view, QEvent.MouseButtonRelease, handle_at(handle, 90), Qt.NoButton)
    assert view.snapshot() == before and view.history == [] and not view.desks_in_the_air()


@pytest.mark.parametrize("interrupt", [
    lambda tab: press(tab, "Students"), lambda tab: tab.view.undo(), lambda tab: tab.view.set_floor((20, 20)),
    lambda tab: send(tab.view, QEvent.MouseMove, QPointF(5, 5), Qt.NoButton)])
def test_turning_is_forgotten_if_something_else_happens(desks_of, interrupt):
    tab = desks_of()
    view = tab.view
    view.select(view.desks)
    view.rotate_selected(90)  # something to undo: other students at the desks
    handle = grab(view, 45)
    interrupt(tab)
    assert view.turning is None and not view.desks_in_the_air()
    send(view, QEvent.MouseButtonRelease, handle_at(handle, 45), Qt.NoButton)
    assert view.angles() == {} and seats_on_screen(tab) == seats_on_disk("A")


def test_dragging_still_moves_the_desks(desks_of):
    view = desks_of().view
    view.select(view.desks)
    mouse(view, QEvent.MouseButtonPress, 4, 4)
    mouse(view, QEvent.MouseMove, 5, 5)
    mouse(view, QEvent.MouseMove, 6, 6)
    assert view.desks_in_the_air() and view.handle() is None
    mouse(view, QEvent.MouseButtonRelease, 6, 6)
    assert view.handle().middle == QPointF(8 * STEP, 8 * STEP)
    drag(view, (6, 6), (4, 4))
    assert view.handle().middle == QPointF(6 * STEP, 6 * STEP)


def test_wheel_does_nothing_while_turning(desks_of):
    view = desks_of().view
    view.set_zoom(2)
    view.centerOn(view.desks[0])
    view.select([view.desks[0]])
    handle, before = grab(view, 30), (view.verticalScrollBar().value(), view.zoom())
    for modifier in (Qt.NoModifier, Qt.ControlModifier):
        wheel(view, -120, modifier)
    assert (view.verticalScrollBar().value(), view.zoom()) == before
    view.stop_turning()
    wheel(view, -120, Qt.NoModifier)
    assert view.verticalScrollBar().value() != before[0] and handle


def test_keys_do_nothing_while_turning(desks_of, monkeypatch):
    view = desks_of().view
    view.select(view.desks)
    view.rotate_selected(90)  # something to undo
    before = view.snapshot()
    handle = grab(view, 45)
    monkeypatch.setattr(QApplication, "mouseButtons", staticmethod(lambda: Qt.LeftButton))  # sent events hold none
    for key, modifiers in ((Qt.Key_R, Qt.NoModifier), (Qt.Key_Delete, Qt.NoModifier), (Qt.Key_Left, Qt.NoModifier),
                           (Qt.Key_Z, Qt.ControlModifier)):
        QTest.keyClick(view, key, modifiers)
    assert view.snapshot() == before and view.turning and len(view.history) == 1
    send(view, QEvent.MouseButtonRelease, handle_at(handle, 45), Qt.NoButton)
    assert set(view.angles().values()) == {45} and len(view.history) == 2


def test_mouse_pointer_shows_the_handle(desks_of):
    view = desks_of().view
    view.select(view.desks)
    handle = view.handle()
    send(view, QEvent.MouseMove, handle_at(handle), Qt.NoButton)
    assert view.viewport().cursor().shape() == Qt.OpenHandCursor
    grab(view, 15)
    assert view.viewport().cursor().shape() == Qt.ClosedHandCursor
    send(view, QEvent.MouseButtonRelease, handle_at(handle, 15), Qt.NoButton)
    send(view, QEvent.MouseMove, QPointF(5, 5), Qt.NoButton)
    assert view.viewport().cursor().shape() == Qt.ArrowCursor


def orange(view):
    """How many pixels of the canvas have the colour of the handle?"""
    image = view.viewport().grab().toImage().convertToFormat(QImage.Format_RGB32)
    point = view.mapFromScene(handle_at(view.handle() or orange.handle))
    return sum(image.pixelColor(x, y).name() == "#ff6b35" for x in range(point.x() - 10, point.x() + 11)
               for y in range(point.y() - 10, point.y() + 11))


def test_handle_is_painted_and_disappears(desks_of):
    view = desks_of().view
    view.select(view.desks)
    orange.handle = view.handle()
    assert orange(view) > 20
    view.select([])
    assert orange(view) == 0


def test_handle_is_painted_again_after_a_shaky_click(desks_of):
    view = desks_of(rows=1, cols=1, students=1).view
    view.select(view.desks)
    QApplication.processEvents()  # the window settles now, not in the middle of the drag, where it would move the desk
    painted, arrow = orange(view), view.mapFromScene(handle_at(view.handle()))
    start = view.mapToScene(view.mapFromScene(QPointF(5 * STEP, 5 * STEP)))
    send(view, QEvent.MouseButtonPress, start)
    for _ in range(2):  # Qt paints only what is reported as changed
        away = start + QPointF(4, 4) / view.zoom()
        assert repainted(view, lambda: send(view, QEvent.MouseMove, away)).contains(arrow)
        assert not view.is_handle_shown
        assert repainted(view, lambda: send(view, QEvent.MouseMove, start)).contains(arrow)
        assert view.is_handle_shown
    send(view, QEvent.MouseButtonRelease, start, Qt.NoButton)
    assert orange(view) == painted and view.history == []


def test_arrow_is_painted_and_removed_with_the_selection(desks_of):
    view = desks_of(rows=1, cols=1, students=1).view
    view.select(view.desks)
    arrow = view.mapFromScene(handle_at(view.handle()))
    view.select([])
    for desks in (view.desks, []):
        assert repainted(view, lambda: view.select(desks)).contains(arrow)


def test_arrow_is_painted_again_after_scrolling(desks_of):
    view = desks_of(rows=1, cols=1, students=1).view
    view.select(view.desks)
    view.set_zoom(2)
    view.centerOn(view.desks[0])
    QApplication.processEvents()
    bar = view.verticalScrollBar()
    middle = bar.value()
    for value in range(middle + 20, middle + 200, 20):  # the arrow changes to the other side on the way
        region = repainted(view, lambda: bar.setValue(value))
        arrow = view.mapFromScene(handle_at(view.handle()))
        if view.viewport().rect().contains(arrow):
            assert region.contains(arrow), value


def repainted(view, action):
    """The part of the canvas that Qt paints anew because of this action. The rest keeps what it showed before."""
    class Recorder(QObject):
        region = QRegion()

        def eventFilter(self, watched, event):
            if event.type() == QEvent.Paint:
                self.region += event.region()
            return False

    QApplication.processEvents()  # what was waiting to be painted
    recorder = Recorder()
    view.viewport().installEventFilter(recorder)
    action()
    QApplication.processEvents()
    view.viewport().removeEventFilter(recorder)
    return recorder.region


def test_arrow_follows_desks_that_are_moved_with_a_key(desks_of):
    view = desks_of(rows=1, cols=1, students=1).view
    view.select(view.desks)
    old = view.mapFromScene(handle_at(view.handle()))
    region = repainted(view, lambda: QTest.keyClick(view, Qt.Key_Right))
    new = view.mapFromScene(handle_at(view.handle()))
    assert new.x() - old.x() > 20 and region.contains(old) and region.contains(new)


@pytest.mark.parametrize("arm", [80, -80])
def test_impossible_turn_is_red(arm):
    image = QImage(200, 200, QImage.Format_RGB32)
    image.fill(Qt.white)
    painter = QPainter(image)
    RotateHandle(QPointF(100, 100), QRectF(-50, -50, 100, 100), arm, 1).paint(painter, 0, is_possible=False)
    painter.end()
    colours = {image.pixelColor(x, y).name() for x in range(85, 116) for y in range(100 - arm - 10, 100 - arm + 11)}
    assert "#c0392b" in colours and "#ff6b35" not in colours
