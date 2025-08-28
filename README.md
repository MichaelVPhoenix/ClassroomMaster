# ClassroomMaster Desktop - Seating Plan Manager

**A comprehensive desktop application for teachers to create, manage, and organize classroom seating arrangements.**

## Overview

ClassroomMaster Desktop is a PyQt5-based application designed to help educators efficiently manage classroom seating plans. The software provides an intuitive interface for creating multiple classes, adding students with photos, and organizing seating arrangements through drag-and-drop functionality.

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
- Interactive drag-and-drop seat assignment
- Click-to-select and move students between seats
- Visual feedback with hover effects and selection highlighting
- Seat swapping functionality
- Random arrangement generator
- Empty seat indicators with position labels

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
- **SeatWidget**: Custom QLabel with drag-drop support and visual feedback
- **ClassTab**: Main workspace for individual class management
- **StudentDialog**: Modal form for adding/editing student details
- **HTMLClassParser**: Utility for importing data from HTML files

### Data Storage
- **settings.json**: Class configuration (name, dimensions, photo folder)
- **students.csv**: Student records with all personal information
- **seating_arrangement.csv**: Seat assignments linking students to positions
- **class_list.csv**: Master list of all available classes

### File Organization
```
project_root/
├── ClassroomMaster.py     # Main application file
├── html_parser.py         # HTML import functionality
├── classes/               # Data directory
│   ├── class_list.csv    # Master class registry
│   └── [class_folders]/   # Individual class data
└── classroommaster.log    # Application logging
```

## Dependencies

### Required Libraries
- **PyQt5**: GUI framework and widgets
- **BeautifulSoup4**: HTML parsing for import functionality (optional)

### Python Standard Libraries
- json, csv, os, sys, pathlib, datetime, logging, tempfile, shutil, re, math

## Installation Requirements

1. Python 3.7+ environment
2. PyQt5: `pip install PyQt5`
3. BeautifulSoup4 (optional): `pip install beautifulsoup4`

## Usage Workflow

1. **Launch Application**: Run ClassroomMaster.py
2. **Create Class**: Use "Create New Class" with custom dimensions
3. **Add Students**: Input student details and photos via dialog forms
4. **Assign Seats**: Drag students to seats or click-select and move
5. **Arrange Layout**: Use manual placement or random arrangement
6. **Export Results**: Generate PDF seating plans for printing
7. **Save Progress**: All changes auto-save to persistent storage

## Error Handling and Logging

The application includes comprehensive error handling with file-based logging. All operations are logged to `classroommaster.log` with timestamps and error details. Critical errors display user-friendly message boxes while technical details are captured in logs.

## License and Copyright

Copyright (c) 2025 Michael Phoenix (Mykhailo Pozdnikin). All rights reserved. Redistribution, modification, or commercial use without explicit permission is strictly prohibited.

---

This application serves as a practical tool for classroom management, combining intuitive design with robust functionality to help educators organize their teaching environments efficiently.
