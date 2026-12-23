"""Where the name, photo or number goes inside a seat, in the PDF and on the screen.

All sizes are in dots of the printer, or in pixels of the screen without zoom.
"""
import math
from dataclasses import dataclass

from PyQt5.QtCore import QRect, Qt
from PyQt5.QtGui import QFont

COMMON_SIZE_AT_LEAST = 9  # so one long name cannot make all the others tiny
WORDS = Qt.AlignCenter | Qt.TextWordWrap
ANYWHERE = WORDS | Qt.TextWrapAnywhere  # also breaks lines inside a word


@dataclass
class Place:
    """What to draw in a seat, and where."""
    text: str
    font: QFont
    flags: int
    area: QRect
    photo_area: QRect = None

    def draw_text(self, painter):
        painter.setFont(self.font)
        painter.drawText(self.area, self.flags, self.text)


class SeatLayout:
    """The space inside a seat. Texts and photos stand upright in it, also if the desk stands at an angle."""
    NAME_SIZES = range(14, 5, -1)
    TINY_SIZES = (5, 4)  # only for names that do not fit otherwise
    NUMBER_SIZES = range(12, 0, -1)

    @staticmethod
    def font(size, bold):
        return QFont("Arial", size, QFont.Bold if bold else QFont.Normal)

    def __init__(self, middle_x, middle_y, side, angle, margin):
        """margin: free space along the edges of the desk"""
        self.middle_x = middle_x
        self.middle_y = middle_y
        self.half = side / 2 - margin
        self.cos = abs(math.cos(math.radians(angle)))
        self.sin = abs(math.sin(math.radians(angle)))
        self.lowest = self.half * (self.cos + self.sin)  # from the middle down to the lowest corner

    def width(self, top, bottom):
        """How wide an upright rectangle between these heights can be. Heights are counted from the middle downwards."""
        far = max(abs(top), abs(bottom))
        if far > self.lowest + 0.001:  # rounding must not make a seat look full
            return 0
        width = (self.half - far * self.sin) / self.cos
        if self.sin:
            width = min(width, (self.half - far * self.cos) / self.sin)
        return max(0, int(2 * width))

    def area(self, top, bottom, width):
        return QRect(round(self.middle_x - width / 2), round(self.middle_y + top), int(width), int(bottom - top))

    def photo_height(self, bottom, shape):
        """How high a photo can be that ends at this height. shape: its width divided by its height"""
        low, high = 0, bottom + self.lowest
        for _ in range(12):
            height = (low + high) / 2
            if shape * height <= self.width(bottom - height, bottom):
                low = height
            else:
                high = height
        return low

    def place_text(self, painter, text, sizes, bold=True, flags=WORDS, shape=None, photo_share=0):
        """The Place for a text in the first of these font sizes that fits, or None.

        shape: of the photo above the text, or None without one.
        photo_share: only sizes that leave the photo this much of the height it could have without a text
        """
        for size in sizes:
            font = self.font(size, bold)
            painter.setFont(font)
            metrics = painter.fontMetrics()
            best, best_photo = None, 0
            for lines in range(1, int(2 * self.lowest / metrics.lineSpacing()) + 1):
                height = lines * metrics.lineSpacing()
                if shape is None:
                    bottoms = [height / 2]
                else:  # further up, a desk at an angle is wider, but then the photo gets smaller
                    bottoms = [self.lowest * (n / 12) for n in range(12, 0, -1)]
                    if not self.sin:
                        bottoms = bottoms[:1]
                for bottom in bottoms:
                    area = self.area(bottom - height, bottom, self.width(bottom - height, bottom))
                    if area.width() <= 0:
                        continue
                    needed = metrics.boundingRect(area, flags, text)
                    if needed.width() > area.width() or needed.height() > area.height():
                        continue
                    if shape is None:
                        return Place(text, font, flags, area)
                    photo_bottom = bottom - height - metrics.lineSpacing() / 4
                    photo_height = self.photo_height(photo_bottom, shape)
                    if photo_height > best_photo:
                        best_photo = photo_height
                        best = Place(text, font, flags, area, self.area(
                            photo_bottom - photo_height, photo_bottom, shape * photo_height))
            if best and best_photo >= photo_share * self.largest_photo(shape):
                return best
        return None

    def largest_photo(self, shape):
        """The height of a photo in the middle of a seat without a text."""
        return max(self.photo_height(self.lowest * (n / 12), shape) for n in range(13))

    def place_name(self, painter, name, shape=None, largest_size=None):
        """The Place for the name of a student. shape: of the photo, or None without one"""
        sizes = [size for size in self.NAME_SIZES if size <= (largest_size or size)]
        # A long name in a small seat takes space from the photo, then gets a tiny font, and at last breaks inside words.
        for sizes, flags, photo_share in ((sizes, WORDS, 0.6), (sizes, WORDS, 0.4), (self.TINY_SIZES, WORDS, 0.25),
                                          (self.TINY_SIZES[-1:], ANYWHERE, 0.25)):
            place = self.place_text(painter, name, sizes, True, flags, shape, photo_share)
            if place:
                return place
        # Only a very long name in a tiny seat gets here. Three dots show that something is missing.
        for length in range(len(name) - 1, 0, -1):
            place = self.place_text(painter, name[:length] + "...", self.TINY_SIZES[-1:], True, ANYWHERE, shape, 0.25)
            if place:
                return place
        # A name is more important than its photo, for example than one that is only a thin line.
        return self.place_name(painter, name, None, largest_size) if shape else None

    def place_number(self, painter, number):
        """The Place for the number of an empty seat. In a tiny seat, the word "Seat" is left out."""
        return (self.place_text(painter, f"Seat {number}", [size for size in self.NUMBER_SIZES if size > 3], False, Qt.AlignCenter)
                or self.place_text(painter, str(number), self.NUMBER_SIZES, False, Qt.AlignCenter))


class ScreenSeatLayout(SeatLayout):
    """The same on the screen, with fonts in pixels: they must not depend on the text size set in Windows."""
    NAME_SIZES = range(18, 8, -1)
    TINY_SIZES = (8, 7, 6)
    NUMBER_SIZES = range(15, 0, -1)

    @staticmethod
    def font(size, bold):
        font = QFont("Arial")
        font.setPixelSize(size)
        font.setBold(bold)
        return font


def common_size(sizes):
    """The largest font size for all names, so that the page looks even: four out of five names can have it."""
    return max(COMMON_SIZE_AT_LEAST, sorted(sizes)[len(sizes) // 5]) if sizes else SeatLayout.NAME_SIZES[0]
