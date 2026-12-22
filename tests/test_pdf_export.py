import os

import pytest
from PyQt5.QtCore import QRect, Qt
from PyQt5.QtGui import QPainter, QPixmap
from PyQt5.QtWidgets import QDialog, QDialogButtonBox, QPushButton

import class_storage
import ClassTab as class_tab_module
import room
from PdfDialog import LARGEST_SEATS, PdfDialog
from Student import Student
from conftest import reopen


@pytest.fixture
def export(dialogs, monkeypatch):
    """Export to PDF and return (seat rectangles in mm, page height in mm).

    export.page_width is the page width in mm.
    export.outlines holds the outline colour of each seat, export.widths the width of its line in mm.
    """
    def run(tab, filename="plan.pdf"):
        rects, page = [], {}

        class RecordingPainter(QPainter):
            def drawRect(self, x, y, w, h):
                mm = 25.4 / self.device().resolution()
                page["height"] = self.device().pageRect().height() * mm
                run.page_width = self.device().pageRect().width() * mm
                rects.append((x * mm, y * mm, w * mm, h * mm))
                run.outlines.append(self.pen().color().name())
                run.widths.append(self.pen().widthF() * mm)
                super().drawRect(x, y, w, h)

        monkeypatch.setattr(class_tab_module, "QPainter", RecordingPainter)
        dialogs.save_file = filename
        tab.export_to_pdf()
        return rects, page.get("height")
    run.outlines = []
    run.widths = []
    return run


def test_export_writes_a_pdf_with_every_seat(open_tab, export, dialogs):
    rects, _ = export(open_tab("A", rows=2, cols=4))
    assert len(rects) == 8 and dialogs.kinds() == ["information"]
    with open("plan.pdf", "rb") as f:
        assert f.read(5) == b"%PDF-"


def test_every_seat_frame_has_the_same_visible_width(open_tab, export):
    export(open_tab("A", students=1, rows=1, cols=3))  # one taken seat, two empty ones
    assert len(export.widths) == 3 and len(set(export.widths)) == 1
    assert export.widths[0] >= 0.1, "the frame is too thin to be seen"


def test_cancelled_export_does_nothing(open_tab, export, dialogs):
    assert export(open_tab("A"), filename="") == ([], None)
    assert dialogs.shown == [] and not os.path.exists("plan.pdf")


def test_pdf_shifts_the_seats_behind_aisles(open_tab, export):
    tab = open_tab("A", rows=2, cols=3, aisle_after_cols=[0], aisle_after_rows=[0])
    rects, _ = export(tab)
    (x0, y0, w, h), (x1, _, _, _), (x2, _, _, _), (_, y3, _, _) = rects[:4]
    # In mm. Not "> 0": rounding alone puts seats without an aisle a hair apart.
    assert x1 - (x0 + w) > 0.1 and y3 - (y0 + h) > 0.1
    assert x2 - (x1 + w) == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize("turned", [False, True], ids=["wide", "deep"])
def test_pdf_of_desks_half_a_desk_apart(open_tab, export, turned):
    # A wide room is limited by the width of the page, a deep one by its height.
    desks = [(0, 0), (0, 2), (1, 4), (3, 3), (2, 8), (0, 13)]
    if turned:
        desks = [(col, row) for row, col in desks]
    desks.sort()
    class_storage.create(class_storage.ClassData("Room", desks=desks))
    rects, height = export(reopen("Room"))
    side = rects[0][2]
    assert len(rects) == len(desks) and side > 5
    for x, y, w, h in rects:
        assert x >= 0 and y >= 0 and x + w <= export.page_width and y + h <= height
        assert w == h == pytest.approx(side)
    x0, y0 = rects[desks.index((0, 0))][:2]
    for (row, col), (x, y, _, _) in zip(desks, rects):  # every desk at its place, half a desk per step
        assert (x - x0, y - y0) == (pytest.approx(col * side / 2, abs=0.05), pytest.approx(row * side / 2, abs=0.05))
    for i, (x, y, w, h) in enumerate(rects):
        for x2, y2, _, _ in rects[:i]:
            assert x >= x2 + side - 0.01 or x2 >= x + w - 0.01 or y >= y2 + side - 0.01 or y2 >= y + h - 0.01


# --- the page --------------------------------------------------------------

def page_of(open_tab, export, dialogs, page, **size):
    """(width, height, side of a seat) in mm"""
    dialogs.pdf_page = page
    rects, height = export(open_tab("A", **size))
    return export.page_width, height, rects[0][2]


@pytest.mark.parametrize("orientation, paper, wide, long_side", [
    ("Portrait", "A4", False, 297), ("Landscape", "A4", True, 297), ("Portrait", "A3", False, 420), ("Landscape", "A3", True, 420),
])
def test_chosen_page_is_used(open_tab, export, dialogs, orientation, paper, wide, long_side):
    width, height, _ = page_of(open_tab, export, dialogs, (orientation, paper))
    assert (width > height) == wide and max(width, height) == pytest.approx(long_side, abs=12)


@pytest.mark.parametrize("rows, cols, wide", [(2, 10, True), (10, 2, False)])
def test_automatic_page_gives_the_largest_seats(open_tab, export, dialogs, rows, cols, wide):
    sides = {}
    for orientation in ("Portrait", "Landscape", LARGEST_SEATS):
        width, height, sides[orientation] = page_of(open_tab, export, dialogs, (orientation, "A4"), rows=rows, cols=cols)
    assert sides[LARGEST_SEATS] == max(sides.values()) and sides["Portrait"] != sides["Landscape"]
    assert (width > height) == wide


def test_desks_at_an_angle_stay_on_the_page(open_tab, dialogs, monkeypatch):
    corners, texts = [], []

    class RecordingPainter(QPainter):
        def drawRect(self, *args):
            page = self.device().pageRect()
            polygon = self.transform().mapToPolygon(QRect(*args))
            corners.append([(point.x() / page.width(), point.y() / page.height()) for point in polygon])
            super().drawRect(*args)

        def drawText(self, *args):
            texts.append((args[-1], self.transform().isRotating()))
            super().drawText(*args)

    desks, angles = room.moved(*room.turned(room.LAYOUTS["Islands of 6"](2, 3), {}, 30), 4, 4)
    student = Student("Ada", "Example", student_id="s0")
    class_storage.create(class_storage.ClassData("Room", desks, "", {"s0": student}, {desks[0]: "s0"}, angles=angles))
    monkeypatch.setattr(class_tab_module, "QPainter", RecordingPainter)
    dialogs.save_file = "plan.pdf"
    reopen("Room").export_to_pdf()
    assert dialogs.kinds() == ["information"] and len(corners) == 6
    assert all(0 <= x <= 1 and 0 <= y <= 1 for desk in corners for x, y in desk)
    assert all(desk[0][0] != pytest.approx(desk[3][0], abs=0.001) for desk in corners)  # the left edge is slanted
    assert ("Ada Example", False) in texts and not any(slanted for _, slanted in texts)  # all texts are upright


def test_large_room_with_angles_and_photos_stays_on_the_page(dialogs, monkeypatch, tmp_path):
    inside, photos = [], []

    class RecordingPainter(QPainter):
        def check(self, rect):
            page = self.device().pageRect()
            area = self.transform().mapRect(rect)
            inside.append(area.left() >= 0 and area.top() >= 0 and area.right() <= page.width()
                          and area.bottom() <= page.height())

        def drawRect(self, *args):
            self.check(QRect(*args))
            super().drawRect(*args)

        def drawPixmap(self, x, y, pixmap):
            self.check(QRect(x, y, pixmap.width(), pixmap.height()))
            photos.append(self.transform().isRotating())
            super().drawPixmap(x, y, pixmap)

    picture = QPixmap(60, 60)
    picture.fill(Qt.red)
    assert picture.save(str(tmp_path / "p.png"))
    desks = [(row * 3 + 0.5, col * 3 + 0.5) for row in range(20) for col in range(20)]
    angles = {desk: (15, 45, 75)[i % 3] for i, desk in enumerate(desks) if i % 7 == 0 or i in (19, 380, 399)}
    seats = {desks[0]: "s0", desks[1]: "s1", desks[399]: "s2"}
    students = {sid: Student("Ada", sid, "", str(tmp_path / "p.png"), sid) for sid in seats.values()}
    class_storage.create(class_storage.ClassData("Room", desks, "", students, seats, angles=angles))
    monkeypatch.setattr(class_tab_module, "QPainter", RecordingPainter)
    tab = reopen("Room")
    assert len(tab.desks) == 400 and tab.desk_angles == angles and len(tab.seating_arrangement) == 3
    dialogs.save_file = "plan.pdf"
    tab.export_to_pdf()
    assert dialogs.kinds() == ["information"]
    assert len(photos) == 3 and not any(photos) and len(inside) == 403 and all(inside)


def test_empty_floor_does_not_shrink_the_seats(open_tab, export):
    class_storage.create(class_storage.ClassData("Small", [(0, 0), (0, 2)]))
    class_storage.create(class_storage.ClassData("Large", [(60, 40), (60, 42)], room_size=(100, 100)))
    small, large = export(reopen("Small")), export(reopen("Large"))
    assert len(small[0]) == 2 and small == large


def test_cancelled_page_choice_exports_nothing(open_tab, export, dialogs):
    dialogs.pdf_page = None
    assert export(open_tab("A")) == ([], None)
    assert dialogs.shown == [] and not os.path.exists("plan.pdf")


def test_page_choice_is_remembered_until_the_tab_is_closed(open_tab, export, dialogs):
    tab = open_tab("A")
    dialogs.pdf_page = ("Landscape", "A3")
    export(tab)
    export(tab)
    assert dialogs.pdf_pages_offered == [(LARGEST_SEATS, "A4"), ("Landscape", "A3")]


@pytest.mark.parametrize("button, result", [("Export", QDialog.Accepted), ("Cancel", QDialog.Rejected)])
def test_page_window_gives_the_choice(button, result):
    dialog = PdfDialog("Portrait", "A3")
    assert dialog.get_page() == ("Portrait", "A3")
    dialog.orientation_box.setCurrentText("Landscape")
    dialog.paper_box.setCurrentText("A4")
    buttons = dialog.findChild(QDialogButtonBox)
    next(b for b in buttons.findChildren(QPushButton) if b.text().replace("&", "") == button).click()
    assert dialog.result() == result and dialog.get_page() == ("Landscape", "A4")


# --- long names ------------------------------------------------------------

LONG_NAMES = [("Christopher", "Montgomery-Featherstonehaugh"),
              ("Bartholomew-Maximilian", "Wolfeschlegelsteinhausenbergerdorff " * 6),
              ("Jo", "Ng")]


@pytest.fixture
def drawing(dialogs, monkeypatch):
    """Export to PDF and return the seats, photos and texts in it, in dots of the printer."""
    def run(tab):
        seats, photos, texts, page = [], [], [], {}

        class RecordingPainter(QPainter):
            def drawRect(self, *args):
                seats.append(QRect(*args))
                super().drawRect(*args)

            def drawPixmap(self, x, y, pixmap):
                photos.append(QRect(x, y, pixmap.width(), pixmap.height()))
                super().drawPixmap(x, y, pixmap)

            def drawText(self, *args):
                page["width"] = self.device().pageRect().width()
                if isinstance(args[0], int):  # (x, y, text)
                    width = self.fontMetrics().horizontalAdvance(args[2])
                    texts.append((args[2], args[0] + width <= page["width"], None, self.font().pointSize()))
                else:  # (rectangle, flags, text)
                    needed = self.fontMetrics().boundingRect(*args)
                    fits = needed.width() <= args[0].width() and needed.height() <= args[0].height()
                    texts.append((args[2], fits, QRect(args[0]), self.font().pointSize()))
                super().drawText(*args)

        monkeypatch.setattr(class_tab_module, "QPainter", RecordingPainter)
        dialogs.save_file = "plan.pdf"
        tab.export_to_pdf()
        assert texts and dialogs.kinds()[-1] == "information"
        return seats, photos, texts
    return run


def give_photo(student, tmp_path):
    pixmap = QPixmap(100, 300)
    pixmap.fill(Qt.red)
    assert pixmap.save(str(tmp_path / "photo.png"))
    student.photo_path = str(tmp_path / "photo.png")


@pytest.mark.parametrize("photo", [False, True])
def test_long_names_in_tiny_seats(open_tab, drawing, tmp_path, photo):
    tab = open_tab("A", students=3, rows=20, cols=20)
    for i, (first, last) in enumerate(LONG_NAMES):
        tab.students[f"s{i}"] = Student(first, last.strip(), "", student_id=f"s{i}")
        if photo:
            give_photo(tab.students[f"s{i}"], tmp_path)
    seats, photos, texts = drawing(tab)
    names = [t for t in texts[1:] if not t[0].startswith("Seat ")]
    assert len(names) == 3 and all(fits for _, fits, _, _ in names)
    for i, (text, _, rect, _) in enumerate(names):
        full = tab.students[f"s{i}"].get_full_name()
        assert text == full or (text.endswith("...") and full.startswith(text[:-3]))
        assert seats[i].contains(rect)
    # Only the extreme name needs dots without a photo; beside a photo there is less room.
    assert names[1][0].endswith("...") and len(names[1][0]) > 15 and names[2][0] == "Jo Ng"
    assert photo or names[0][0] == "Christopher Montgomery-Featherstonehaugh"
    assert len(photos) == (3 if photo else 0)
    for seat, picture, (_, _, rect, _) in zip(seats, photos, names):
        assert seat.contains(picture) and picture.bottom() < rect.top() and picture.height() > seat.height() // 5


def test_ordinary_name_keeps_its_font_and_place(open_tab, drawing, tmp_path):
    tab = open_tab("A", students=1, rows=2, cols=4)
    give_photo(tab.students["s0"], tmp_path)
    seats, photos, texts = drawing(tab)
    text, fits, rect, size = texts[1]
    assert (text, fits, size) == ("Name0 Surname0", True, 12)
    seat = seats[0]
    assert rect.top() - seat.top() == pytest.approx(seat.height() * 0.65 + 2, abs=2)
    assert rect.height() == pytest.approx(seat.height() * 0.35 - 7, abs=2)
    assert photos[0].bottom() < rect.top() and photos[0].height() > seat.height() // 2


def test_extremely_long_class_name_ends_in_dots_on_the_page(open_tab, drawing):
    tab = open_tab("A", students=2)
    tab.class_name = "Further Mathematics " * 30
    _, _, texts = drawing(tab)
    title, fits, _, _ = texts[0]
    assert fits and title.startswith("Seating Plan - Further") and title.endswith(", Size = 2") and "…" in title


@pytest.mark.parametrize("orientation", ["Portrait", "Landscape"])
@pytest.mark.parametrize("desks, room_size", [([(0, 0), (98, 98)], (100, 100)),
                                              (sorted(room.grid(20, 20).values()), None),
                                              (sorted([*room.grid(20, 20).values(), (98, 98)]), (100, 100))],
                         ids=["far_corners", "20x20", "20x20_in_the_largest_room"])
def test_numbers_of_empty_seats_fit_in_the_largest_rooms(drawing, dialogs, desks, room_size, orientation):
    class_storage.create(class_storage.ClassData("Room", desks=desks, room_size=room_size))
    dialogs.pdf_page = (orientation, "A4")
    seats, _, texts = drawing(reopen("Room"))
    labels = texts[1:]
    assert len(seats) == len(labels) == len(desks)
    for number, (seat, (text, fits, rect, _)) in enumerate(zip(seats, labels), 1):
        assert text in (f"Seat {number}", str(number)) and fits and seat.contains(rect)
