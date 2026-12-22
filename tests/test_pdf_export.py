import os

import pytest
from PyQt5.QtCore import QRect, Qt
from PyQt5.QtGui import QPainter, QPixmap

import ClassTab as class_tab_module
from Student import Student


@pytest.fixture
def export(dialogs, monkeypatch):
    """Export to PDF and return (seat rectangles in mm, page height in mm).

    export.outlines holds the outline colour of each seat, export.widths the width of its line in mm.
    """
    def run(tab, filename="plan.pdf"):
        rects, page = [], {}

        class RecordingPainter(QPainter):
            def drawRect(self, x, y, w, h):
                mm = 25.4 / self.device().resolution()
                page["height"] = self.device().pageRect().height() * mm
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
