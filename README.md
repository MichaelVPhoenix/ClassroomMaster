# ClassroomMaster Desktop - Seating Plan Manager

**A comprehensive desktop application for teachers to create, manage, and organize classroom seating arrangements.**

## Overview

ClassroomMaster Desktop is a PyQt5-based application designed to help educators efficiently manage classroom seating plans. The software provides an intuitive interface for creating multiple classes, adding students with photos, and organizing seating arrangements with simple clicks.

**Documentation:** [current status](docs/STATUS.md) · [how it is built](docs/ARCHITECTURE.md) · [known issues](docs/KNOWN_ISSUES.md)

## Key Features

### Class Management
- Create multiple classes with customizable grid layouts (1-20 rows/columns)
- Save and load class data automatically
- Rename classes with validation for file system compatibility
- Import classes from HTML files (with BeautifulSoup4 parsing)
- Delete classes with confirmation dialogs

### Student Management
- Add students with name, surname, and preferred name fields
- Upload and assign individual student photos
- Auto-assign photos from folder based on name matching
- Edit existing student information
- Remove students with automatic seat cleanup

### Seating Arrangements
- Drag a student from the list or from another seat onto a seat
- Or click a student, then a seat, to assign or move them
- Visual feedback with hover effects and selection highlighting
- Seat swapping functionality
- Random arrangement generator
- Empty seat indicators with position labels
- Aisles between columns or rows

### Photo Integration
- Support for common image formats (JPG, PNG, BMP, GIF)
- Automatic photo scaling and positioning in seat widgets
- Combined photo and name display in seating plan
- Folder-based batch photo assignment

### Export and Persistence
- Export seating plans to PDF with proper formatting
- Automatic save functionality for all changes
- CSV-based data storage for students and arrangements
- JSON settings files for class configuration
- Cross-session data persistence

### User Interface
- Multi-tab interface for handling multiple classes
- Welcome tab with recent classes and quick actions
- Responsive grid layout that adapts to window resizing
- Context menus for seat-specific actions
- Status bar feedback for user actions
- Modern styling with hover effects

## Technical Architecture

### Core Components
- **Student Class**: Data model for student information with ID generation
- **SeatWidget**: Custom QLabel that shows one seat with visual feedback
- **ClassTab**: Main workspace for individual class management
- **StudentDialog**: Modal form for adding/editing student details
- **HTMLClassParser**: Utility for importing data from HTML files

### Data Storage
- **settings.json**: Class configuration (name, dimensions, photo folder, aisles)
- **students.csv**: Student records with all personal information
- **seating_arrangement.csv**: Seat assignments linking students to positions

### File Organization
```
project_root/
├── ClassroomMaster.py       # Starts the app
├── MainWindow.py            # Window, menu, tabs, import
├── WelcomeTab.py            # Home tab
├── ClassTab.py              # One class: students, seats, PDF, saving
├── SeatWidget.py            # One seat
├── Student.py               # Student data
├── *Dialog.py               # Dialogs
├── class_storage.py         # Reads and writes classes
├── html_parser.py           # HTML import
├── tests/                   # Automatic tests
├── docs/                    # Status, structure, known issues
├── .claude/                 # Agents and hook that check every update
├── classes/                 # Saved classes (never committed)
└── classroommaster.log      # Log of the last run (never committed)
```

## Installation

Python 3.11 is the tested version.

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe ClassroomMaster.py
```

`requirements.txt` holds what the app needs (PyQt5, beautifulsoup4). `requirements-dev.txt` adds pytest.

A `ClassroomMaster.exe` does not change when the code does. Build it again after changes (settings: `ClassroomMaster.spec`).

## Where your data is saved

Classes are saved in `classes/`, and the log in `classroommaster.log`, both next to the program (the `.exe` or the `.py` files). Copy `classes/` to make a backup. The environment variable `CLASSROOMMASTER_DATA` names another folder.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest -q
```

Tests use made-up students in temporary folders. "xfailed" means a [known bug](docs/KNOWN_ISSUES.md) that is still open.

## Usage Workflow

1. **Launch Application**: Run ClassroomMaster.py
2. **Create Class**: Use "Create New Class" with custom dimensions
3. **Add Students**: Input student details and photos via dialog forms
4. **Assign Seats**: Drag a student onto a seat, or click the student and then the seat
5. **Arrange Layout**: Use manual placement or random arrangement
6. **Export Results**: Generate PDF seating plans for printing
7. **Save Progress**: All changes auto-save to persistent storage

## Error Handling and Logging

The application includes comprehensive error handling with file-based logging. All operations are logged to `classroommaster.log` with timestamps and error details. Critical errors display user-friendly message boxes while technical details are captured in logs.

## License and Copyright

Copyright (c) 2025 Michael Phoenix (Mykhailo Pozdnikin). All rights reserved. Redistribution, modification, or commercial use without explicit permission is strictly prohibited.

---

This application serves as a practical tool for classroom management, combining intuitive design with robust functionality to help educators organize their teaching environments efficiently.
