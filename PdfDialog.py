from PyQt5.QtPrintSupport import QPrinter
from PyQt5.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout

LARGEST_SEATS = "Automatic (largest seats)"
ORIENTATIONS = {  # {text: the orientations to choose from}
    LARGEST_SEATS: (QPrinter.Portrait, QPrinter.Landscape),
    "Portrait": (QPrinter.Portrait,),
    "Landscape": (QPrinter.Landscape,),
}
PAPERS = {"A4": QPrinter.A4, "A3": QPrinter.A3}


class PdfDialog(QDialog):
    """Asks for the page of the PDF."""

    def __init__(self, orientation, paper, parent=None):
        """orientation, paper: the texts chosen at first."""
        super().__init__(parent)
        self.setWindowTitle("Export to PDF")
        self.orientation_box = QComboBox()
        self.orientation_box.addItems(ORIENTATIONS)
        self.orientation_box.setCurrentText(orientation)
        self.paper_box = QComboBox()
        self.paper_box.addItems(PAPERS)
        self.paper_box.setCurrentText(paper)

        layout = QFormLayout(self)
        layout.addRow("Page:", self.orientation_box)
        layout.addRow("Paper:", self.paper_box)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Export")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def get_page(self):
        """(orientation, paper) as texts."""
        return self.orientation_box.currentText(), self.paper_box.currentText()
