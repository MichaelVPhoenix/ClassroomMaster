# ClassroomMaster Desktop - Seating Plan Manager

**A comprehensive desktop application for teachers to create, manage, and organize classroom seating arrangements.**

## Overview

ClassroomMaster Desktop is a PyQt5-based application designed to help educators efficiently manage classroom seating plans. The software provides an intuitive interface for creating multiple classes, adding students with photos, and organizing seating arrangements with simple clicks.

**Documentation:** [current status](docs/STATUS.md) · [how it is built](docs/ARCHITECTURE.md) · [known issues](docs/KNOWN_ISSUES.md) · [iSAMS plan](docs/ISAMS_PLAN.md)

## Key Features

### Class Management
- Create multiple classes, each starting with rows and columns of desks (1-20 each)
- Save and load class data automatically
- Rename classes with validation for file system compatibility
- Import classes from HTML files (with BeautifulSoup4 parsing)
- Create a class from an Excel spreadsheet ("New Class from Excel")
- Delete classes with confirmation dialogs

### Student Management
- Add students with name, surname, and preferred name fields. One of the three is enough
- Upload and assign individual student photos
- Auto-assign photos from folder based on name matching
- Edit existing student information
- Remove students with automatic seat cleanup

### Students in Excel
- "Open Spreadsheet" in a class writes `students.xlsx` into the class folder and opens it in Excel
- Save it in Excel and go back to the app. It lists the new, changed and removed students and asks before changing the class
- "New Class from Excel" (Home tab or File menu) takes an empty form from the app, or your own filled-in list
- Columns: Name, Surname, Preferred Name, Photo Path (optional) and Student ID. Similar titles, such as Forename, are understood
- Leave "Student ID" as it is in an existing spreadsheet

### Seating Arrangements
- Drag a student from the list or from another seat onto a seat
- Or click a student, then a seat, to assign or move them
- Visual feedback with hover effects and selection highlighting
- Seat swapping functionality
- Random arrangement generator
- Empty seats show their number (1, 2, 3 in reading order)
- "Undo" (Ctrl+Z) and "Redo" (Ctrl+Y) for seating, the random arrangement, desks and room size, up to 100 steps while the class is open. They do not cover adding, editing or removing students

### Desks
The room is part of the class window. "Move: Students | Desks" above it decides what dragging moves. With "Desks" the desk tools appear. Every change is saved at once.
- Set the width and depth of the room, from 1 to 50 desks
- Start from a layout: rows, pairs, islands of 4, a U-shape (open at the top) or an n-shape (open at the bottom)
- Or copy the room of another class, with its size (without its students)
- Drag desks, which snap into place in steps of half a desk, or move them with the arrow keys
- Rotate a desk or a whole island in steps of 15 degrees: drag the round arrow above the selected desks, click "Rotate Left" or "Rotate Right", or press Shift+R or R. Rotated desks move in steps of an eighth of a desk. Names and photos stay upright
- Double-click a desk to select its whole island, double-click the floor to add a desk
- Remove desks
- Students stay at their desk. The app asks before anyone loses a seat

### Photo Integration
- Support for common image formats (JPG, PNG, BMP, GIF)
- Automatic photo scaling and positioning in seat widgets
- Combined photo and name display in seating plan
- Folder-based batch photo assignment

### Export and Persistence
- Export seating plans to PDF on one page: A4 or A3, portrait, landscape or automatic for the largest seats
- The screen and the PDF show only the part of the room with desks
- Automatic save functionality for all changes
- CSV-based data storage for students and arrangements
- JSON settings files for class configuration
- Cross-session data persistence

### User Interface
- Multi-tab interface for handling multiple classes
- Welcome tab with recent classes and quick actions
- The whole class fits into the window. Zoom with the slider, "-", "+" or Ctrl + mouse wheel. "Whole Class" fits it in again
- Context menus for seat-specific actions
- Status bar feedback for user actions
- Modern styling with hover effects

## Technical Architecture

### Core Components
- **Student Class**: Data model for student information with ID generation
- **DeskItem**: One desk on the canvas, with visual feedback
- **RoomView**: The canvas with the room, undo and redo
- **RoomPanel**: The controls around the canvas
- **ClassTab**: Main workspace for individual class management
- **StudentDialog**: Modal form for adding/editing student details
- **HTMLClassParser**: Utility for importing data from HTML files
- **spreadsheet**: Writes, reads and compares the Excel file of a class

### Data Storage
- **settings.json**: Class name, photo folder and room size
- **students.csv**: Student records with all personal information
- **seating_arrangement.csv**: One line per desk: its place, the student who sits there, if any, and its angle (only in classes that need it)
- **students.xlsx**: The students in Excel, only after "Open Spreadsheet"

### File Organization
```
project_root/
├── ClassroomMaster.py       # Starts the app
├── MainWindow.py            # Window, menu, tabs, import
├── WelcomeTab.py            # Home tab
├── ClassTab.py              # One class: students, seating, PDF, saving
├── RoomPanel.py             # Controls around the room
├── RoomView.py              # The room on screen: mouse, keys, zoom, undo
├── DeskItem.py              # One desk
├── RotateHandle.py          # The round arrow that rotates desks
├── seat_layout.py           # Places names and photos, on screen and in the PDF
├── room.py                  # Where desks stand, room size, ready-made layouts
├── Student.py               # Student data
├── *Dialog.py               # Dialogs
├── class_storage.py         # Reads and writes classes
├── html_parser.py           # HTML import
├── spreadsheet.py           # The Excel file with the students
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

`requirements.txt` holds what the app needs (PyQt5, beautifulsoup4, openpyxl). Run the install line again if you set up `.venv` before. Opening the spreadsheet needs Excel or another program that opens `.xlsx` files. `requirements-dev.txt` adds pytest.

A `ClassroomMaster.exe` does not change when the code does. Build it again after changes (settings: `ClassroomMaster.spec`):

```powershell
.venv\Scripts\python.exe -m pip install pyinstaller
.venv\Scripts\python.exe -m PyInstaller --distpath dist-new ClassroomMaster.spec
```

The new file is then in `dist-new/`. Close the app and copy it to where your classes are.

## Where your data is saved

Classes are saved in `classes/`, and the log in `classroommaster.log`, both next to the program (the `.exe` or the `.py` files). Copy `classes/` to make a backup. The environment variable `CLASSROOMMASTER_DATA` names another folder.

Classes saved before the room editor existed are converted when they are next saved, which includes opening and closing them. Older versions of the app cannot use them after that, so back up `classes/` first. A class with rotated desks can only be opened by versions that can rotate. See [current status](docs/STATUS.md).

## Tests

```powershell
.venv\Scripts\python.exe -m pytest -q
```

Tests use made-up students in temporary folders. "xfailed" means a [known bug](docs/KNOWN_ISSUES.md) that is still open.

## Usage Workflow

1. **Launch Application**: Run ClassroomMaster.py
2. **Create Class**: Use "Create New Class" with a number of rows and columns, or "New Class from Excel"
3. **Add Students**: Input student details and photos via dialog forms, or all at once with "Open Spreadsheet"
4. **Assign Seats**: Drag a student onto a seat, or click the student and then the seat
5. **Arrange**: Click "Desks" to set up the desks, then "Students" to place students by hand or at random
6. **Export Results**: Generate PDF seating plans for printing
7. **Save Progress**: All changes auto-save to persistent storage

## Error Handling and Logging

The application includes comprehensive error handling with file-based logging. All operations are logged to `classroommaster.log` with timestamps and error details. Critical errors display user-friendly message boxes while technical details are captured in logs.

## License and Copyright

Copyright (c) 2025 Michael Phoenix (Mykhailo Pozdnikin). All rights reserved. Redistribution, modification, or commercial use without explicit permission is strictly prohibited.

---

This application serves as a practical tool for classroom management, combining intuitive design with robust functionality to help educators organize their teaching environments efficiently.
