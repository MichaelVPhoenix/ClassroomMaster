import logging
import sys
import os

import class_storage
from MainWindow import MainWindow

# Add this with the other imports at the top
try:
    from bs4 import BeautifulSoup
    HTML_IMPORT_AVAILABLE = True
except ImportError:
    HTML_IMPORT_AVAILABLE = False

# Setup logging to file instead of console
log_file = class_storage.data_folder() / "classroommaster.log"
try:
    log_handler = logging.FileHandler(log_file, mode='w', encoding='utf-8')  # 'w' mode overwrites the file each time
except OSError:
    log_handler = logging.NullHandler()  # main() tells the user if this folder cannot be used
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[log_handler],
    force=True
)


# Redirect stdout and stderr to the log file
class LogRedirect:
    def __init__(self, logger, log_level):
        self.logger = logger
        self.log_level = log_level

    def write(self, message):
        if message.strip():
            try:
                self.logger.log(self.log_level, message.strip())
            except UnicodeEncodeError:
                # Fallback: encode to UTF-8 and decode with replacement for safety
                safe_message = message.strip().encode('utf-8', errors='replace').decode('utf-8')
                self.logger.log(self.log_level, safe_message)

    def flush(self):
        pass


# Redirect print statements to log file
sys.stdout = LogRedirect(logging.getLogger(), logging.INFO)
sys.stderr = LogRedirect(logging.getLogger(), logging.ERROR)

# Add debug information at the start
logging.info("=== ClassroomMaster Starting ===")
logging.info(f"Python version: {sys.version}")
logging.info(f"Current working directory: {os.getcwd()}")
logging.info(f"Data folder: {class_storage.data_folder()}")

# Check if PyQt5 is installed
try:
    from PyQt5.QtWidgets import QApplication

    logging.info("PyQt5 successfully imported")
except ImportError as e:
    logging.info(f"ERROR: PyQt5 not found: {e}")
    logging.info("Please install PyQt5 with: pip install PyQt5")
    sys.exit(1)

from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QTabWidget, QDialog, QMessageBox, QAction)


logging.info("All imports successful")


def main():
    logging.info("Starting application...")
    try:
        app = QApplication(sys.argv)
        app.setApplicationName("ClassroomMaster Desktop")
        app.setOrganizationName("Educational Tools")

        app.setStyle('Fusion')

        # Set a custom palette for a more modern look
        from PyQt5.QtCore import Qt
        from PyQt5.QtGui import QPalette, QColor

        palette = QPalette()
        palette.setColor(QPalette.Window, QColor(240, 240, 240))
        palette.setColor(QPalette.WindowText, Qt.black)
        palette.setColor(QPalette.Base, Qt.white)
        palette.setColor(QPalette.AlternateBase, QColor(245, 245, 245))
        app.setPalette(palette)

        logging.info("Creating main window...")
        window = MainWindow()

        logging.info("Showing window...")
        window.show()

        logging.info("Application window should now be visible!")
        logging.info("Entering event loop...")

        sys.exit(app.exec_())

    except Exception as e:
        logging.info(f"CRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()
        message = str(e)
        if isinstance(e, OSError):
            message += f"\n\nThe program must be allowed to write in its folder:\n{class_storage.data_folder()}"
        QMessageBox.critical(None, "ClassroomMaster cannot start", message)


if __name__ == '__main__':
    main()
