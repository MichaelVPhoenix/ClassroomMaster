import contextlib
import logging

from PyQt5.QtCore import QEvent, Qt, QTimer
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QTabWidget, QDialog, QInputDialog, QMessageBox, QAction)

import class_storage
import room
import spreadsheet
from ClassTab import ClassTab
from ExcelClassDialog import ExcelClassDialog
from HelpDialog import HelpDialog
from ImportClassDialog import ImportClassDialog
from NewClassDialog import NewClassDialog
from Student import Student
from WelcomeTab import WelcomeTab
from html_parser import HTMLClassParser


class MainWindow(QMainWindow):
    def __init__(self):
        logging.info("Creating MainWindow...")
        super().__init__()
        self.setWindowTitle("ClassroomMaster Desktop - Seating Plan Manager")
        self.setGeometry(100, 100, 1200, 800)
        self.tab_widget = QTabWidget()
        self.spreadsheet_timer = QTimer(self)  # so that the click that activates this window is over first
        self.spreadsheet_timer.setSingleShot(True)
        self.spreadsheet_timer.setInterval(200)
        self.spreadsheet_timer.timeout.connect(self.check_spreadsheet)
        self.welcome_tab = WelcomeTab(self)

        class_storage.classes_folder().mkdir(parents=True, exist_ok=True)
        class_storage.remove_deleted()

        self.setup_ui()
        logging.info("MainWindow created successfully")

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout(central_widget)

        self.create_menu_bar()

        self.tab_widget.setTabsClosable(True)
        self.tab_widget.tabCloseRequested.connect(self.close_class_tab)
        self.tab_widget.currentChanged.connect(lambda index: self.spreadsheet_timer.start())

        # Add welcome tab as the first tab
        self.tab_widget.addTab(self.welcome_tab, "🏠 Home")

        # Make the home tab non-closable
        self.tab_widget.tabBar().setTabButton(0, self.tab_widget.tabBar().RightSide, None)

        layout.addWidget(self.tab_widget)

        self.statusBar().showMessage("Welcome to ClassroomMaster - Ready to organize your classroom!")

    def create_menu_bar(self):
        menubar = self.menuBar()

        file_menu = menubar.addMenu('File')

        new_class_action = QAction('New Class', self)
        new_class_action.setShortcut('Ctrl+N')
        new_class_action.triggered.connect(self.new_class)
        file_menu.addAction(new_class_action)

        excel_class_action = QAction('New Class from Excel', self)
        excel_class_action.triggered.connect(self.new_class_from_excel)
        file_menu.addAction(excel_class_action)

        open_class_action = QAction('Open Class', self)
        open_class_action.setShortcut('Ctrl+O')
        open_class_action.triggered.connect(self.open_class_dialog)
        file_menu.addAction(open_class_action)

        file_menu.addSeparator()

        delete_class_action = QAction('Delete Class', self)
        delete_class_action.triggered.connect(self.delete_class_dialog)
        file_menu.addAction(delete_class_action)

        file_menu.addSeparator()

        save_all_action = QAction('Save All Classes', self)
        save_all_action.setShortcut('Ctrl+S')
        save_all_action.triggered.connect(self.save_all_classes)
        file_menu.addAction(save_all_action)

        file_menu.addSeparator()

        exit_action = QAction('Exit', self)
        exit_action.setShortcut('Ctrl+Q')
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        help_menu = menubar.addMenu('Help')

        user_guide_action = QAction('User Guide', self)
        user_guide_action.setShortcut('F1')
        user_guide_action.triggered.connect(self.show_user_guide)
        help_menu.addAction(user_guide_action)

        help_menu.addSeparator()

        about_action = QAction('About', self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    # --- open tabs ---

    def class_tabs(self):
        """The tabs of all open classes, so without the Home tab."""
        tabs = [self.tab_widget.widget(i) for i in range(self.tab_widget.count())]
        return [tab for tab in tabs if isinstance(tab, ClassTab)]

    def find_tab(self, folder):
        """The tab of the class in this folder, or None. Tab titles do not help: classes can have the same name."""
        return next((tab for tab in self.class_tabs() if tab.folder == folder), None)

    def remove_tab(self, class_tab):
        """Take a tab away without saving it."""
        self.tab_widget.removeTab(self.tab_widget.indexOf(class_tab))
        class_tab.deleteLater()

    # --- creating, opening, closing, deleting ---

    def new_class(self):
        try:
            dialog = NewClassDialog(self)
            if dialog.exec_() == QDialog.Accepted:
                class_info = dialog.get_class_info()
                class_name = class_info['name']
                folder = class_storage.create(
                    class_storage.ClassData(class_name, room.LAYOUTS["Rows"](class_info['rows'], class_info['cols'])))
                self.open_class(folder)
                self.statusBar().showMessage(f"Created new class: {class_name}")

        except Exception as e:
            logging.error("Creating a class failed", exc_info=True)
            QMessageBox.critical(self, "Error", f"Failed to create new class: {str(e)}")

    def new_class_from_excel(self):
        """Create a class with the students of a spreadsheet."""
        try:
            dialog = ExcelClassDialog(self)
            if dialog.exec_() != QDialog.Accepted:
                return
            students = {}
            for row in dialog.content.rows:
                spreadsheet.add_student(students, row)
            rows, cols = (min(n, class_storage.MAX_GRID_SIZE)
                          for n in HTMLClassParser.calculate_optimal_grid_size(len(students)))
            class_name = dialog.class_name()
            folder = class_storage.create(class_storage.ClassData(class_name, room.LAYOUTS["Rows"](rows, cols),
                                                                  students=students))
            self.open_class(folder)
            self.statusBar().showMessage(f"Created class from Excel: {class_name} ({len(students)} students)")
            unused = dialog.content.unused
            QMessageBox.information(
                self, "Class Created", f"Created class '{class_name}' with {len(students)} students."
                + (f"\n\nNot used from the file: {spreadsheet.short_list(unused)}" if unused else "")
                + spreadsheet.missing_photos(students.values())
                + f"\n\nThe class now has a spreadsheet of its own. To change its students in Excel, click \"Open "
                f"Spreadsheet\" in the class. Later changes in '{dialog.file.name}' do not reach the class.")
        except Exception as e:
            logging.error("Creating a class from a spreadsheet failed", exc_info=True)
            QMessageBox.critical(self, "Error", f"The class could not be created:\n\n{e}")

    def changeEvent(self, event):
        """The user comes back to this window, maybe from Excel."""
        super().changeEvent(event)
        if event.type() == QEvent.ActivationChange and self.isActiveWindow():
            self.spreadsheet_timer.start()

    def check_spreadsheet(self):
        """Was the spreadsheet of the class on the screen saved in Excel meanwhile?"""
        class_tab = self.tab_widget.currentWidget()
        if not isinstance(class_tab, ClassTab) or QApplication.activeModalWidget():  # when that closes, this window is active again
            return
        if QApplication.mouseButtons() != Qt.NoButton:  # a question now would take the release of the button
            self.spreadsheet_timer.start()
            return
        class_tab.check_spreadsheet()

    def choose_class(self, title, question):
        """Let the user pick a saved class. Returns (text shown for it, folder), or None."""
        classes = class_storage.saved_classes_by_label()
        if not classes:
            QMessageBox.information(self, "Info", "No classes found.")
            return None
        label, ok = QInputDialog.getItem(self, title, question, list(classes), 0, False)
        return (label, classes[label]) if ok and label in classes else None

    def open_class_dialog(self):
        choice = self.choose_class("Open Class", "Select a class to open:")
        if choice:
            self.open_class(choice[1])

    def open_class(self, folder):
        """Show the class saved in this folder. If it is already open, go to its tab."""
        folder = class_storage.classes_folder() / folder  # the name of the folder is enough
        class_tab = self.find_tab(folder)
        if class_tab is None:
            try:
                class_tab = ClassTab(folder)
            except Exception as e:
                logging.error(f"Opening {folder} failed", exc_info=True)
                QMessageBox.critical(
                    self, "Class Not Opened",
                    f"The class in the folder '{folder.name}' cannot be opened. Its files were not changed.\n\n{e}"
                )
                return
            if not self.confirm_ignored_seats(class_tab):
                class_tab.deleteLater()
                return
            self.tab_widget.addTab(class_tab, class_tab.tab_title())

        self.tab_widget.setCurrentWidget(class_tab)
        self.statusBar().showMessage(f"Opened class: {class_tab.class_name}")
        self.welcome_tab.refresh_recent_classes()

    def confirm_ignored_seats(self, class_tab):
        """If a class was loaded without some of its seats: may it be shown like that?"""
        seats = class_tab.ignored_seats
        if not seats:
            return True
        shown = "\n".join(f"• {seat}" for seat in seats[:10])
        more = f"\n... and {len(seats) - 10} more" if len(seats) > 10 else ""
        reply = QMessageBox.question(
            self, "Seats Without a Student",
            f"Some entries in the seating plan of class '{class_tab.class_name}' fit no student or no free desk:\n\n"
            f"{shown}{more}\n\nThis happens if a student was deleted in students.csv, or if Excel changed the "
            "student IDs.\n\nLoad the class without these entries? They are then removed from the file at the next "
            "save. If you choose No, the files stay as they are.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        return reply == QMessageBox.Yes

    def reload_class(self, class_tab):
        """Open the class of this tab again, because another program changed its files."""
        index = self.tab_widget.indexOf(class_tab)
        if index < 0:  # closed meanwhile
            return
        try:
            new_tab = ClassTab(class_tab.folder)
        except Exception as e:
            logging.error(f"Loading {class_tab.folder} again failed", exc_info=True)
            QMessageBox.critical(self, "Error", f"The changed files of class '{class_tab.class_name}' "
                                                f"cannot be loaded:\n\n{e}")
            return
        if not self.confirm_ignored_seats(new_tab):
            new_tab.deleteLater()  # the old tab stays, and its next save notices the changed files again
            return
        is_current = self.tab_widget.currentWidget() is class_tab
        self.remove_tab(class_tab)
        self.tab_widget.insertTab(index, new_tab, new_tab.tab_title())
        if is_current:
            self.tab_widget.setCurrentWidget(new_tab)
        self.statusBar().showMessage(f"Loaded again, because another program changed its files: {new_tab.class_name}")
        self.welcome_tab.refresh_recent_classes()

    def close_class_tab(self, index):
        class_tab = self.tab_widget.widget(index)
        if not isinstance(class_tab, ClassTab):  # the Home tab stays open
            return
        saved = class_tab.save_class_data()
        if not saved and not class_tab.files_kept and not self.confirm_unsaved([class_tab]):
            return

        self.remove_tab(class_tab)
        self.statusBar().showMessage(f"Closed class: {class_tab.class_name}")
        self.welcome_tab.refresh_recent_classes()

    def delete_class_dialog(self):
        choice = self.choose_class("Delete Class", "Select a class to delete:")
        if choice:
            self.delete_class(*choice)

    def delete_class(self, label, folder):
        """Ask, then delete a class with everything in its folder."""
        reply = QMessageBox.question(
            self, "Confirm Deletion",
            f"Are you sure you want to permanently delete the class '{label}'?\n\nThis action cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        try:
            rest = class_storage.delete(folder) if folder.exists() else None
            class_tab = self.find_tab(folder)
            if class_tab:
                self.remove_tab(class_tab)
            self.statusBar().showMessage(f"Deleted class: {label}")
            if rest:
                QMessageBox.warning(self, "Files Left", f"Class '{label}' has been deleted, but some of its files could "
                                                        "not be removed yet. The app tries again at its next start."
                                                        f"\n\n{rest}")
            else:
                QMessageBox.information(self, "Success", f"Class '{label}' has been deleted.")
        except Exception as e:
            logging.error(f"Deleting {folder} failed", exc_info=True)
            hint = " Is one of its files open in another program, for example Excel?" if isinstance(e, OSError) else ""
            QMessageBox.critical(self, "Error", f"The class '{label}' could not be deleted.{hint}\n\n{e}")
        self.welcome_tab.refresh_recent_classes()

    # --- saving ---

    def save_open_classes(self):
        """Save every open class. Returns the tabs for which that failed."""
        return [class_tab for class_tab in self.class_tabs() if not class_tab.save_class_data()]

    def save_all_classes(self):
        """Save all currently open classes"""
        failed = self.save_open_classes()
        saved_count = sum(tab not in failed and not tab.files_kept for tab in self.class_tabs())
        self.statusBar().showMessage(f"Saved {saved_count} classes")
        if saved_count and not failed:
            QMessageBox.information(self, "Success", f"Saved {saved_count} classes successfully.")

    def confirm_unsaved(self, class_tabs):
        """After a failed save: may these tabs be closed anyway?"""
        names = ", ".join(class_tab.class_name for class_tab in class_tabs)
        reply = QMessageBox.question(
            self, "Not Saved",
            f"The latest changes could not be saved: {names}\n\nClose anyway and lose them?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        return reply == QMessageBox.Yes

    def show_about(self):
        QMessageBox.about(self, "About ClassroomMaster Desktop",
                          """ClassroomMaster Desktop - Seating Plan Manager

 Version 1.0

 A desktop application for creating and managing classroom 
 seating plans.

 Features:
 • Create multiple classes with customizable grid layouts
 • Add students with photos and personal information
 • Drag-and-drop seat assignment
 • Auto photo assignment from folder
 • Random seating arrangement
 • Export seating plans to PDF
 • Save and load class data
 • Importing classes from existing HTML
 • Creating and editing classes in Excel


 Created for teachers who need a simple, efficient way to manage 
 classroom seating arrangements.



 Copyright (c) 2025 Michael Phoenix (Mykhailo Pozdnikin). 
 All rights reserved.
 Redistribution, modification, or commercial use without 
 explicit permission is strictly prohibited.
 """)

    def closeEvent(self, event):
        # With files_kept the user has just decided about that class, so do not ask again.
        failed = [class_tab for class_tab in self.save_open_classes() if not class_tab.files_kept]
        if failed and not self.confirm_unsaved(failed):
            event.ignore()
            return
        event.accept()

    # --- importing ---

    def import_class_from_html(self):
        """Import class from HTML file"""
        try:
            dialog = ImportClassDialog(self)
            if dialog.exec_() == QDialog.Accepted:
                import_data = dialog.get_import_data()

                if not import_data:
                    QMessageBox.warning(self, "Warning", "No class data to import.")
                    return

                # Check if importing all classes
                if import_data.get('import_all', False):
                    self._import_all_classes(import_data['parser'])
                else:
                    # Original single class import
                    self._import_single_class(import_data)

        except ImportError:
            QMessageBox.critical(
                self, "Missing Dependency",
                "BeautifulSoup4 is required for HTML import.\n\n"
                "Please install it with: pip install beautifulsoup4"
            )
        except Exception as e:
            QMessageBox.critical(self, "Import Error", f"Failed to import class:\n{str(e)}")

    def _import_single_class(self, import_data):
        """Import a single class (original logic moved here)"""
        class_name = import_data['class_name']
        class_data = import_data['class_data']
        rows = import_data['rows']
        cols = import_data['cols']
        self._imported_students(class_data)  # if there are none, stop before asking to replace a class

        if self._folder_to_replace(class_name):
            reply = QMessageBox.question(
                self, "Class Already Exists",
                f"There is already a class named '{class_name}'.\n\n"
                f"Do you want to replace it with the imported data?\n\n"
                f"Warning: This will permanently delete its students, seating plan and room.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return

        self._create_imported_class(class_name, class_data, rows, cols)

    def _import_all_classes(self, parser):
        """Import all classes from the parser"""
        class_names = parser.get_class_names()

        if not class_names:
            QMessageBox.warning(self, "Warning", "No classes found to import.")
            return

        # Show confirmation dialog
        reply = QMessageBox.question(
            self, "Import All Classes",
            f"This will import {len(class_names)} classes:\n\n" +
            "\n".join([f"• {name}" for name in class_names[:10]]) +
            (f"\n... and {len(class_names) - 10} more" if len(class_names) > 10 else "") +
            f"\n\nAny existing classes with the same names will be replaced.\n\n"
            f"Continue with import?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        # Import each class
        imported_count = 0
        failed_imports = []

        for class_name in class_names:
            try:
                class_data = parser.get_class_data(class_name)
                student_count = len(class_data["students"])
                rows, cols = parser.calculate_optimal_grid_size(student_count)

                # Create the class
                self._create_imported_class(class_name, class_data, rows, cols, show_success=False)
                imported_count += 1

            except Exception as e:
                failed_imports.append(f"{class_name}: {str(e)}")

        # Show results
        message = f"Successfully imported {imported_count} classes."
        if failed_imports:
            message += f"\n\nFailed to import {len(failed_imports)} classes:\n"
            message += "\n".join(failed_imports[:5])
            if len(failed_imports) > 5:
                message += f"\n... and {len(failed_imports) - 5} more"

        QMessageBox.information(self, "Import Complete", message)

        self.statusBar().showMessage(f"Imported {imported_count} classes")

    def _create_imported_class(self, class_name, class_data, rows, cols, show_success=True):
        """Save an imported class and open it. Of a class that already has this name only the photo folder is kept."""
        data = class_storage.ClassData(class_name, room.LAYOUTS["Rows"](rows, cols),
                                       students=self._imported_students(class_data))
        folder = self._folder_to_replace(class_name)
        if folder:
            with contextlib.suppress(class_storage.ClassFileError):  # a damaged class can be replaced too
                data.photo_folder_path = class_storage.load(folder).photo_folder_path
            with contextlib.suppress(OSError):  # the students in its spreadsheet are replaced too, so do not ask about them
                mark = spreadsheet.mark((folder / spreadsheet.FILE_NAME).read_bytes())
                data.spreadsheet = {"mark": mark, "rows": None}
            old_tab = self.find_tab(folder)
            # If this fails halfway, the old tab knows the new files and can still save the old class again.
            class_storage.save(folder, data, old_tab.known_files if old_tab else None)
            if old_tab:
                self.remove_tab(old_tab)  # it still holds the old class
        else:
            folder = class_storage.create(data)
        self.open_class(folder)

        if show_success:
            # Show success message
            student_count = len(data.students)
            QMessageBox.information(
                self, "Import Successful",
                f"Successfully imported class '{class_name}' with {student_count} students.\n"
                f"Grid size: {rows} rows × {cols} columns"
            )

            self.statusBar().showMessage(f"Imported class: {class_name} ({student_count} students)")

    def _folder_to_replace(self, class_name):
        """The folder of the saved class with this name, or None if there is no such class."""
        folders = class_storage.folders_named(class_name)
        if len(folders) > 1:
            raise ValueError(f"{len(folders)} saved classes are named '{class_name}', so it is unclear which one to "
                             "replace. Please rename or delete all but one of them first.")
        return folders[0] if folders else None

    def _imported_students(self, class_data):
        """The students in parsed class data: {student_id: Student}. Raises an exception if there are none."""

        headers = class_data['headers']
        students_data = class_data['students']

        # Find relevant column indices
        id_idx = self._find_column_index(headers, ['School ID'])
        surname_idx = self._find_column_index(headers, ['Surname', 'Last Name', 'lastname'])
        firstname_idx = self._find_column_index(headers,
                                                ['Forename (Firstname)', 'Forename', 'First Name', 'firstname'],
                                                taken=[surname_idx])
        preferred_idx = self._find_column_index(headers, ['Preferred Name', 'preferred_name'],
                                                taken=[surname_idx, firstname_idx])
        photo_idx = self._find_column_index(headers, ['Photo Path', 'photo_path'])

        students = {}
        for student_row in students_data:
            # Extract student information
            id = student_row[id_idx] if 0 <= id_idx < len(student_row) else ""
            surname = student_row[surname_idx] if 0 <= surname_idx < len(student_row) else ""
            firstname = student_row[firstname_idx] if 0 <= firstname_idx < len(student_row) else ""
            preferred_name = student_row[preferred_idx] if 0 <= preferred_idx < len(
                student_row) else ""  # Add this line
            photo_path = student_row[photo_idx] if 0 <= photo_idx < len(student_row) else ""

            # Clean up names
            id = id.strip()
            surname = surname.strip()
            firstname = firstname.strip()
            preferred_name = preferred_name.strip()  # Add this line

            # Skip if both names are empty
            if not surname and not firstname:
                continue

            # Create student object
            student = Student(
                student_id=id,
                name=firstname,
                surname=surname,
                preferred_name=preferred_name,  # Add this line
                photo_path=photo_path
            )

            students[student.student_id] = student
        if not students:
            logging.warning(f"No students to import, columns: {headers}")
            raise ValueError("No student names were found. The app needs a column such as 'Surname' or 'Forename'. "
                             "Nothing was changed.")
        return students

    def _find_column_index(self, headers, possible_names, taken=()):
        """Find the index of a column by trying multiple possible names. The best match wins, -1 means none.

        taken: columns that already have another meaning. A column "Name" is similar to several names.
        """
        headers = [header.strip().lower() for header in headers]
        names = [name.lower() for name in possible_names]
        for matches in (lambda header, name: header == name,
                        lambda header, name: name in header,
                        lambda header, name: header in name):
            for i, header in enumerate(headers):
                if header and i not in taken and any(matches(header, name) for name in names):
                    return i
        return -1  # Not found

    def show_user_guide(self):
        """Show the user guide dialog"""
        help_dialog = HelpDialog(self)
        help_dialog.exec_()
