import csv
import json
import logging
import os
import datetime

from PyQt5.QtWidgets import (QMainWindow, QWidget, QVBoxLayout,
                             QTabWidget, QDialog, QMessageBox, QAction)

from ClassTab import ClassTab
from HelpDialog import HelpDialog
from ImportClassDialog import ImportClassDialog
from NewClassDialog import NewClassDialog
from Student import Student
from WelcomeTab import WelcomeTab


class MainWindow(QMainWindow):
    def __init__(self):
        logging.info("Creating MainWindow...")
        super().__init__()
        self.setWindowTitle("ClassroomMaster Desktop - Seating Plan Manager")
        self.setGeometry(100, 100, 1200, 800)

        os.makedirs("classes", exist_ok=True)

        self.setup_ui()
        self.load_existing_classes()
        logging.info("MainWindow created successfully")

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout(central_widget)

        self.create_menu_bar()

        self.tab_widget = QTabWidget()
        self.tab_widget.setTabsClosable(True)
        self.tab_widget.tabCloseRequested.connect(self.close_class_tab)

        # Add welcome tab as the first tab
        self.welcome_tab = WelcomeTab(self)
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

    def new_class(self):
        try:
            dialog = NewClassDialog(self)
            if dialog.exec_() == QDialog.Accepted:
                class_info = dialog.get_class_info()
                class_name = class_info['name']

                existing_classes = [self.tab_widget.tabText(i) for i in range(self.tab_widget.count())]
                if class_name in existing_classes:
                    QMessageBox.warning(self, "Warning", f"Class '{class_name}' is already open.")
                    return

                try:
                    class_tab = ClassTab(class_name)
                    class_tab.rows = class_info['rows']
                    class_tab.cols = class_info['cols']

                    if hasattr(class_tab, 'rows_spinbox') and hasattr(class_tab, 'cols_spinbox'):
                        class_tab.rows_spinbox.setValue(class_info['rows'])
                        class_tab.cols_spinbox.setValue(class_info['cols'])
                        class_tab.create_grid()

                    tab_index = self.tab_widget.addTab(class_tab, class_name)
                    self.tab_widget.setCurrentIndex(tab_index)

                    self.save_class_list()

                    self.statusBar().showMessage(f"Created new class: {class_name}")
                    self.welcome_tab.refresh_recent_classes()

                except Exception as e:
                    QMessageBox.critical(self, "Error", f"Failed to create class tab: {str(e)}")
                    logging.info(f"Class creation error: {e}")

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to create new class: {str(e)}")
            logging.info(f"New class dialog error: {e}")

    def open_class_dialog(self):
        classes_dir = "classes"
        if not os.path.exists(classes_dir):
            QMessageBox.information(self, "Info", "No classes found.")
            return

        existing_classes = []
        class_list_file = os.path.join(classes_dir, "class_list.csv")

        if os.path.exists(class_list_file):
            try:
                with open(class_list_file, 'r', newline='', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        class_name = row.get('class_name', '')
                        folder_name = row.get('folder_name', class_name)
                        if class_name and os.path.exists(os.path.join(classes_dir, folder_name)):
                            existing_classes.append((class_name, folder_name))
            except:
                pass

        if not existing_classes:
            for item in os.listdir(classes_dir):
                class_path = os.path.join(classes_dir, item)
                if os.path.isdir(class_path) and item != "__pycache__":
                    display_name = item
                    settings_file = os.path.join(class_path, "settings.json")
                    if os.path.exists(settings_file):
                        try:
                            with open(settings_file, 'r', encoding='utf-8') as f:
                                settings = json.load(f)
                                if 'class_name' in settings:
                                    display_name = settings['class_name']
                        except:
                            pass
                    existing_classes.append((display_name, item))

        if not existing_classes:
            QMessageBox.information(self, "Info", "No classes found.")
            return

        class_names = [name for name, folder in existing_classes]
        from PyQt5.QtWidgets import QInputDialog
        selected_name, ok = QInputDialog.getItem(
            self, "Open Class", "Select a class to open:",
            class_names, 0, False
        )

        if ok and selected_name:
            folder_name = selected_name
            for name, folder in existing_classes:
                if name == selected_name:
                    folder_name = folder
                    break

            self.open_class(selected_name, folder_name)

    def open_class(self, class_name, folder_name=None):
        if folder_name is None:
            folder_name = class_name

        existing_classes = [self.tab_widget.tabText(i) for i in range(self.tab_widget.count())]
        if class_name in existing_classes:
            for i in range(self.tab_widget.count()):
                if self.tab_widget.tabText(i) == class_name:
                    self.tab_widget.setCurrentIndex(i)
                    break
            return

        try:
            # Create ClassTab with the folder_name, which will be used to find the correct folder
            class_tab = ClassTab(folder_name)

            # If the class has a different display name in settings, use that
            display_name = class_tab.class_name if hasattr(class_tab, 'class_name') else class_name

            tab_index = self.tab_widget.addTab(class_tab, display_name)
            self.tab_widget.setCurrentIndex(tab_index)
            self.statusBar().showMessage(f"Opened class: {display_name}")

            # Refresh the welcome tab
            self.welcome_tab.refresh_recent_classes()

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to open class '{class_name}': {str(e)}")

    def close_class_tab(self, index):
        # Don't allow closing the home tab
        if index == 0:
            return

        class_name = self.tab_widget.tabText(index)

        class_tab = self.tab_widget.widget(index)
        if class_tab and hasattr(class_tab, 'save_class_data'):  # Add this check
            class_tab.save_class_data()

        self.tab_widget.removeTab(index)
        self.statusBar().showMessage(f"Closed class: {class_name}")

        # Refresh the welcome tab to update recent classes
        self.welcome_tab.refresh_recent_classes()

    def delete_class_dialog(self):
        classes_dir = "classes"
        if not os.path.exists(classes_dir):
            QMessageBox.information(self, "Info", "No classes found to delete.")
            return

        existing_classes = []
        class_list_file = os.path.join(classes_dir, "class_list.csv")

        if os.path.exists(class_list_file):
            try:
                with open(class_list_file, 'r', newline='', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        class_name = row.get('class_name', '')
                        folder_name = row.get('folder_name', class_name)
                        if class_name and os.path.exists(os.path.join(classes_dir, folder_name)):
                            existing_classes.append((class_name, folder_name))
            except:
                pass

        if not existing_classes:
            for item in os.listdir(classes_dir):
                class_path = os.path.join(classes_dir, item)
                if os.path.isdir(class_path) and item != "__pycache__":
                    display_name = item
                    settings_file = os.path.join(class_path, "settings.json")
                    if os.path.exists(settings_file):
                        try:
                            with open(settings_file, 'r', encoding='utf-8') as f:
                                settings = json.load(f)
                                if 'class_name' in settings:
                                    display_name = settings['class_name']
                        except:
                            pass
                    existing_classes.append((display_name, item))

        if not existing_classes:
            QMessageBox.information(self, "Info", "No classes found to delete.")
            return

        class_names = [name for name, folder in existing_classes]
        from PyQt5.QtWidgets import QInputDialog
        selected_name, ok = QInputDialog.getItem(
            self, "Delete Class", "Select a class to delete:",
            class_names, 0, False
        )

        if ok and selected_name:
            reply = QMessageBox.question(
                self, "Confirm Deletion",
                f"Are you sure you want to permanently delete the class '{selected_name}'?\n\nThis action cannot be undone.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )

            if reply == QMessageBox.Yes:
                try:
                    folder_name = selected_name
                    for name, folder in existing_classes:
                        if name == selected_name:
                            folder_name = folder
                            break

                    for i in range(self.tab_widget.count()):
                        if self.tab_widget.tabText(i) == selected_name:
                            self.tab_widget.removeTab(i)
                            break

                    class_folder = os.path.join(classes_dir, folder_name)
                    if os.path.exists(class_folder):
                        import shutil
                        shutil.rmtree(class_folder)

                    self.save_class_list()

                    QMessageBox.information(self, "Success", f"Class '{selected_name}' has been deleted.")
                    self.statusBar().showMessage(f"Deleted class: {selected_name}")
                    self.welcome_tab.refresh_recent_classes()

                except Exception as e:
                    QMessageBox.critical(self, "Error", f"Failed to delete class: {str(e)}")

    def save_all_classes(self):
        """Save all currently open classes"""
        saved_count = 0
        for i in range(self.tab_widget.count()):
            class_tab = self.tab_widget.widget(i)
            if class_tab and hasattr(class_tab, 'save_class_data'):  # Add this check
                class_tab.save_class_data()
                saved_count += 1

        self.statusBar().showMessage(f"Saved {saved_count} classes")
        if saved_count > 0:
            QMessageBox.information(self, "Success", f"Saved {saved_count} classes successfully.")

    def load_existing_classes(self):
        classes_dir = "classes"
        if os.path.exists(classes_dir):
            pass

    def save_class_list(self):
        try:
            classes_dir = "classes"
            class_list_file = os.path.join(classes_dir, "class_list.csv")

            existing_classes = []
            if os.path.exists(classes_dir):
                for item in os.listdir(classes_dir):
                    class_path = os.path.join(classes_dir, item)
                    if os.path.isdir(class_path) and item != "__pycache__":
                        settings_file = os.path.join(class_path, "settings.json")
                        actual_class_name = item

                        if os.path.exists(settings_file):
                            try:
                                with open(settings_file, 'r', encoding='utf-8') as f:
                                    settings = json.load(f)
                                    if 'class_name' in settings:
                                        actual_class_name = settings['class_name']
                            except:
                                pass

                        existing_classes.append((actual_class_name, item))

            with open(class_list_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['class_name', 'folder_name', 'created_date'])
                for class_name, folder_name in existing_classes:
                    writer.writerow([class_name, folder_name, datetime.now().strftime('%Y-%m-%d %H:%M:%S')])

        except Exception as e:
            logging.info(f"Error saving class list: {e}")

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


 Created for teachers who need a simple, efficient way to manage 
 classroom seating arrangements.



 Copyright (c) 2025 Michael Phoenix (Mykhailo Pozdnikin). 
 All rights reserved.
 Redistribution, modification, or commercial use without 
 explicit permission is strictly prohibited.
 """)

    def closeEvent(self, event):
        self.save_all_classes()
        event.accept()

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

        # Check if class already exists (use the updated logic from Issue 1)
        existing_classes = [self.tab_widget.tabText(i) for i in range(self.tab_widget.count())]

        # Also check saved classes on disk
        classes_dir = "classes"
        saved_classes = []
        if os.path.exists(classes_dir):
            class_list_file = os.path.join(classes_dir, "class_list.csv")
            if os.path.exists(class_list_file):
                try:
                    with open(class_list_file, 'r', newline='', encoding='utf-8') as f:
                        reader = csv.DictReader(f)
                        for row in reader:
                            saved_class_name = row.get('class_name', '')
                            folder_name = row.get('folder_name', saved_class_name)
                            if saved_class_name and os.path.exists(os.path.join(classes_dir, folder_name)):
                                saved_classes.append(saved_class_name)
                except:
                    pass

        # Check if class exists
        class_exists_in_tabs = class_name in existing_classes
        class_exists_on_disk = class_name in saved_classes

        if class_exists_in_tabs or class_exists_on_disk:
            if class_exists_on_disk and not class_exists_in_tabs:
                reply = QMessageBox.question(
                    self, "Class Already Exists",
                    f"Class '{class_name}' already exists on disk.\n\n"
                    f"Do you want to replace the existing class data?\n\n"
                    f"Warning: This will permanently delete the existing class data.",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No
                )
                if reply == QMessageBox.No:
                    return
            elif class_exists_in_tabs:
                reply = QMessageBox.question(
                    self, "Class Already Open",
                    f"Class '{class_name}' is currently open.\n\n"
                    f"Do you want to replace it with imported data?\n\n"
                    f"Warning: This will close the current tab and replace all data.",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No
                )
                if reply == QMessageBox.No:
                    return
                else:
                    # Close existing tab
                    for i in range(self.tab_widget.count()):
                        if self.tab_widget.tabText(i) == class_name:
                            self.tab_widget.removeTab(i)
                            break

        # Create and import the class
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

        if reply == QMessageBox.No:
            return

        # Import each class
        imported_count = 0
        failed_imports = []

        for class_name in class_names:
            try:
                class_data = parser.get_class_data(class_name)
                student_count = len(class_data["students"])
                rows, cols = parser.calculate_optimal_grid_size(student_count)

                # Close existing tab if open
                for i in range(self.tab_widget.count()):
                    if self.tab_widget.tabText(i) == class_name:
                        self.tab_widget.removeTab(i)
                        break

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
        self.welcome_tab.refresh_recent_classes()

    def _create_imported_class(self, class_name, class_data, rows, cols, show_success=True):
        """Helper method to create an imported class"""
        # Create new class tab
        class_tab = ClassTab(class_name)
        class_tab.rows = rows
        class_tab.cols = cols

        # Update spinboxes and create grid
        if hasattr(class_tab, 'rows_spinbox') and hasattr(class_tab, 'cols_spinbox'):
            class_tab.rows_spinbox.setValue(rows)
            class_tab.cols_spinbox.setValue(cols)
            class_tab.create_grid()

        # Import students
        class_tab.students.clear()  # <-- clear existing students so we don't append
        self._import_students_from_data(class_tab, class_data)

        # Add tab and switch to it
        tab_index = self.tab_widget.addTab(class_tab, class_name)
        self.tab_widget.setCurrentIndex(tab_index)

        # Save the class
        class_tab.save_class_data()
        self.save_class_list()

        if show_success:
            # Show success message
            student_count = len(class_data['students'])
            QMessageBox.information(
                self, "Import Successful",
                f"Successfully imported class '{class_name}' with {student_count} students.\n"
                f"Grid size: {rows} rows × {cols} columns"
            )

            self.statusBar().showMessage(f"Imported class: {class_name} ({student_count} students)")
            self.welcome_tab.refresh_recent_classes()

    def _import_students_from_data(self, class_tab, class_data):
        """Import students from parsed class data"""

        headers = class_data['headers']
        students_data = class_data['students']

        # Find relevant column indices
        id_idx = self._find_column_index(headers, ['School ID'])
        surname_idx = self._find_column_index(headers, ['Surname', 'Last Name', 'lastname'])
        firstname_idx = self._find_column_index(headers,
                                                ['Forename (Firstname)', 'Forename', 'First Name', 'firstname'])
        preferred_idx = self._find_column_index(headers, ['Preferred Name', 'preferred_name'])  # Add this line
        photo_idx = self._find_column_index(headers, ['Photo Path', 'photo_path'])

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

            # Add to class
            class_tab.students[student.student_id] = student

        # Update the student list
        class_tab.update_student_list()

    def _find_column_index(self, headers, possible_names):
        """Find the index of a column by trying multiple possible names"""
        for i, header in enumerate(headers):
            header_clean = header.strip().lower()
            for name in possible_names:
                if name.lower() in header_clean or header_clean in name.lower():
                    return i
        return -1  # Not found

    def show_user_guide(self):
        """Show the user guide dialog"""
        help_dialog = HelpDialog(self)
        help_dialog.exec_()
