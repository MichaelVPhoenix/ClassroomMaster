import os

import pytest
from PyQt5.QtCore import QPointF, QRect, Qt
from PyQt5.QtGui import QPainter, QPixmap, QTransform
from PyQt5.QtPrintSupport import QPrinter
from PyQt5.QtWidgets import QDialog, QDialogButtonBox, QPushButton

import class_storage
import ClassTab as class_tab_module
import room
from PdfDialog import LARGEST_SEATS, PdfDialog
from Student import Student
from conftest import reopen
from seat_layout import SeatLayout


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
    class_storage.create(class_storage.ClassData("Room", desks, "", students, seats, (100, 100), angles))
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
    """Export to PDF and return the seats, photos and texts in it, in dots of the printer.

    drawing.middles: the middle of each seat on the page, also of those at an angle.
    """
    def run(tab):
        seats, photos, texts, page = [], [], [], {}

        class RecordingPainter(QPainter):
            def drawRect(self, *args):
                seats.append(QRect(*args))
                run.middles.append(self.transform().map(QPointF(args[0] + args[2] / 2, args[1] + args[3] / 2)))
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
    run.middles = []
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


def test_ordinary_name_below_its_photo(open_tab, drawing, tmp_path):
    tab = open_tab("A", students=1, rows=2, cols=4)
    give_photo(tab.students["s0"], tmp_path)
    seats, photos, texts = drawing(tab)
    text, fits, rect, size = texts[1]
    assert (text, fits) == ("Name0 Surname0", True) and size >= 12
    seat, photo = seats[0], photos[0]
    assert photo.bottom() < rect.top() and photo.height() > seat.height() // 2 and rect.bottom() > seat.bottom() - 60
    for part in (photo, rect):
        assert part.center().x() == pytest.approx(seat.center().x(), abs=2) and seat.adjusted(30, 30, -30, -30).contains(part)


def test_name_without_a_photo_is_large_and_in_the_middle(open_tab, drawing):
    seats, _, texts = drawing(open_tab("A", students=8, rows=2, cols=4))
    for seat, (_, fits, rect, size) in zip(seats, texts[1:]):
        assert fits and size == 14
        assert (rect.center() - seat.center()).manhattanLength() <= 4
        assert rect.left() - seat.left() > 30 and seat.right() - rect.right() > 30  # dots, about 47 per mm


def test_one_long_name_does_not_make_the_others_small(open_tab, drawing):
    tab = open_tab("A", students=8, rows=2, cols=4)
    tab.students["s3"] = Student("Bartholomew-Maximilian", "Wolfeschlegelsteinhausenbergerdorff", student_id="s3")
    sizes = [size for _, _, _, size in drawing(tab)[2][1:]]
    assert sizes[3] < 14 and sizes[:3] + sizes[4:] == [14] * 7


def test_all_ordinary_names_have_the_same_size(open_tab, drawing):
    tab = open_tab("A", students=8, rows=2, cols=7)
    for i in range(4):
        tab.students[f"s{i}"] = Student("Alexandrina", "Butterworth", student_id=f"s{i}")
    names = [text for text in drawing(tab)[2][1:] if not text[0].startswith("Seat")]
    assert len(names) == 8 and len({size for _, _, _, size in names}) == 1


@pytest.mark.parametrize("preferred, shown", [("Ada", "Ada Example"), (" ada ", "Ada Example"), ("Addie", "Ada Example (Addie)"),
                                              ("", "Ada Example")])
def test_preferred_name_that_repeats_the_first_name_is_left_out(open_tab, drawing, preferred, shown):
    tab = open_tab("A", students=1)
    tab.students["s0"] = Student("Ada", "Example", preferred, student_id="s0")
    assert drawing(tab)[2][1][0] == shown


@pytest.mark.parametrize("angle", [15, 30, 45, 60, 75])
@pytest.mark.parametrize("shape", [None, (100, 300), (300, 100), (80, 100)])
def test_everything_stays_inside_a_desk_at_an_angle(drawing, tmp_path, angle, shape):
    desks = [(4, 4), (4, 8), (8, 4)]
    path = ""
    if shape:
        picture = QPixmap(*shape)
        picture.fill(Qt.red)
        path = str(tmp_path / "p.png")
        assert picture.save(path)
    students = {"s0": Student("Ada", "Example", "", path, "s0"),
                "s1": Student("Christopher", "Montgomery-Featherstonehaugh", "", path, "s1")}
    class_storage.create(class_storage.ClassData("Room", desks, "", students, dict(zip(desks, students)),
                                                 angles=dict.fromkeys(desks, angle)))
    seats, photos, texts = drawing(reopen("Room"))
    assert len(texts) == 4 and all(fits for _, fits, _, _ in texts) and len(photos) == (2 if shape else 0)
    side = seats[0].width()
    for i, middle in enumerate(drawing.middles):
        for part in [texts[i + 1][2]] + ([photos[i]] if shape and i < 2 else []):
            for corner in (part.topLeft(), part.topRight(), part.bottomLeft(), part.bottomRight()):
                back = QTransform().rotate(-angle).map(QPointF(corner) - middle)  # as if the desk stood straight
                assert max(abs(back.x()), abs(back.y())) <= side / 2 - 30, "too close to an edge"
    assert texts[1][3] >= (9 if shape else 14)


@pytest.mark.parametrize("orientation", ["Portrait", "Landscape"])
@pytest.mark.parametrize("rows, cols", [(1, 1), (2, 3), (4, 5), (5, 6), (5, 8), (3, 8), (6, 7), (7, 5), (10, 12)])
def test_every_name_and_photo_is_drawn_in_rooms_of_all_sizes(open_tab, drawing, dialogs, tmp_path, rows, cols, orientation):
    count = min(rows * cols, 8)
    tab = open_tab("A", students=count, rows=rows, cols=cols)
    for student in tab.students.values():
        give_photo(student, tmp_path)
    dialogs.pdf_page = (orientation, "A4")
    seats, photos, texts = drawing(tab)
    assert [text for text, _, _, _ in texts[1:count + 1]] == [f"Name{i} Surname{i}" for i in range(count)]
    assert len(photos) == count and all(photo.height() > seat.height() // 3 for photo, seat in zip(photos, seats))


@pytest.mark.parametrize("angle", [0, 30])
def test_photo_that_is_only_a_line_does_not_cost_the_name(open_tab, drawing, tmp_path, angle):
    tab = open_tab("A", students=1, rows=2, cols=4)
    if angle:  # only here there is no room at all for such a photo
        tab.desk_angles[tab.desks[0]] = angle
    line = QPixmap(30000, 1)
    line.fill(Qt.red)
    assert line.save(str(tmp_path / "line.png"))
    tab.students["s0"].photo_path = str(tmp_path / "line.png")
    assert drawing(tab)[2][1][:2] == ("Name0 Surname0", True)

@pytest.mark.parametrize("angle", [0, 15, 30, 45])
def test_a_name_with_a_photo_stays_in_desks_of_any_size_and_is_only_cut_with_dots(tmp_path, angle):
    printer = QPrinter(QPrinter.HighResolution)
    printer.setOutputFormat(QPrinter.PdfFormat)
    printer.setOutputFileName(str(tmp_path / "sizes.pdf"))
    painter = QPainter()
    assert painter.begin(printer)
    mm, cut = printer.resolution() / 25.4, []
    try:
        for side in [*range(160, 1400, 310), *range(1400, 2201, 80), *range(2600, 9001, 1280)]:
            seat = SeatLayout(10000, 10000, side, angle, min(mm, side * 0.04))
            for name in ("Ada Example", "Wolfeschlegelsteinhausenbergerdorff" * 3):
                place = seat.place_name(painter, name, 0.75)
                assert place, side
                if place.text != name:
                    assert place.text.endswith("...") and name.startswith(place.text[:-3]), side
                    cut.append(side)
                painter.setFont(place.font)
                needed = painter.fontMetrics().boundingRect(place.area, place.flags, place.text)
                assert needed.width() <= place.area.width() and needed.height() <= place.area.height(), side
                for part in (place.area, place.photo_area):
                    for x in (part.x(), part.x() + part.width()) if part else ():
                        for y in (part.y(), part.y() + part.height()):
                            back = QTransform().rotate(-angle).map(QPointF(x - 10000, y - 10000))
                            assert max(abs(back.x()), abs(back.y())) <= side / 2 + 1, side
    finally:
        painter.end()
    assert cut and min(cut) == 160, "the long name must not fit the smallest desk, or nothing was checked"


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
