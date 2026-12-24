# How the project is built

A PyQt5 desktop app without a database or network access. Each class is a folder with three small files, and a spreadsheet if one was opened.

## Files

| File | What it does |
|---|---|
| `ClassroomMaster.py` | Starts the app: logging, colours, main window |
| `MainWindow.py` | Window, menu and tabs. Creates, opens, deletes and imports classes |
| `WelcomeTab.py` | Home tab: quick actions and class cards |
| `ClassTab.py` | One tab per class: student list, photos, seating, saving, PDF export |
| `RoomPanel.py` | `RoomPanel`: the canvas with the controls around it ("Move: Students / Desks", desk tools, Undo, Redo, zoom) |
| `RoomView.py` | `RoomView`: the canvas with the room. Mouse, keys, zoom, changes of the desks, undo and redo |
| `DeskItem.py` | `DeskItem`: draws one desk with its student or number. Also `drag_student()` |
| `RotateHandle.py` | `RotateHandle`: the frame and round arrow at selected desks, their place and painting. `Turning`: what is known while the arrow is dragged. `direction()` |
| `room.py` | Places and angles of desks, size of the floor: layouts, free places, touching and rotating desks, centring. No window code |
| `PdfDialog.py` | Asks for the page of the PDF: orientation and paper |
| `seat_layout.py` | Where the name, photo or number goes inside a seat, also in a rotated desk. Used by the PDF (`SeatLayout`, `common_size()`) and the screen (`ScreenSeatLayout`) |
| `class_storage.py` | Reads and writes classes. Decides folders and checks names |
| `Student.py` | The data of one student |
| `StudentDialog.py`, `NewClassDialog.py`, `ImportClassDialog.py`, `HelpDialog.py` | The dialogs |
| `spreadsheet.py` | The Excel file with the students: writes it, reads it and finds what was changed. No window code. Uses `openpyxl`, imported only when needed |
| `ExcelClassDialog.py` | `ExcelClassDialog`: "New Class from Excel" |
| `html_parser.py` | Reads classes, students and photos from the school's HTML exports |
| `ClassroomMaster.spec` | PyInstaller settings for building the `.exe` |

```
ClassroomMaster -> MainWindow -> WelcomeTab
                              -> ClassTab -> StudentDialog -> Student
                                          -> RoomPanel -> RoomView -> DeskItem -> seat_layout
                                                               -> RotateHandle
                                          -> PdfDialog
                                          -> seat_layout
                              -> NewClassDialog, HelpDialog
                              -> ImportClassDialog -> html_parser
                              -> ExcelClassDialog -> spreadsheet
                              -> html_parser (grid size for a class from Excel)
MainWindow, ClassTab, ExcelClassDialog -> spreadsheet -> Student, class_storage
MainWindow, WelcomeTab, ClassTab, NewClassDialog, ExcelClassDialog -> class_storage
MainWindow, ClassTab, RoomPanel, RoomView, DeskItem, class_storage -> room
```

## Saved data

`classes/` and the log are next to the program (the `.py` files or the `.exe`), wherever it is started from.
The environment variable `CLASSROOMMASTER_DATA` names another folder. `class_storage.data_folder()` decides.

```
classes/<class name made safe for Windows, with " (2)" and so on if taken>/
    settings.json             class_name, photo_folder_path, room_size, rows (a text, see below), spreadsheet (optional)
    students.csv              student_id, name, surname, preferred_name, photo_path
    seating_arrangement.csv   desk_row, desk_col, student_id (one line per desk, empty ID if free),
                              and angle, only if needed (see below)
    students.xlsx             only after "Open Spreadsheet", see "Spreadsheet"
```

- **The folder identifies a class, not the name.** Two classes may have the same name. Lists then show the folder too.
- **Desk places** are counted from 0 in steps of half a desk. A desk is 2 steps wide and deep (`room.DESK`), so two desks side by side are at (0, 0) and (0, 2). The floor starts at (0, 0) and is at most 100 steps (50 desks) deep and wide (`room.MAX_SIZE`).
- **Angles:** degrees clockwise around the middle of the desk, above 0 and below 90 (a desk is square). Only desks that do not stand straight have one, in `angles` {desk: angle}. The place of a desk is still its upper left corner as if it stood straight, so it can be a fraction.
- **Fourth column `angle`:** written only if a desk stands at an angle or between two steps. All other classes are written without it. Versions built before 2026-12-22 22:40 refuse a class with it. Decimal commas are understood. A fourth column without the header `angle` is ignored.
- **Overlap:** places are rounded, so desks may overlap very slightly (`room.TOLERANCE`, and more when loading, `room.LOAD_TOLERANCE`).
- **Room size:** `room_size` in `settings.json` is [depth, width] of the floor in the same steps. If it is missing or senseless, `ClassData.room_size` is None. `ClassTab.furnish()` then gives the class a floor with 2 desks of free space on each side (`room.MARGIN`, less near the largest size) and moves all desks and seats together. This happens in memory when the class is opened, and is written with the next save (closing the tab saves).
- Seats are numbered 1, 2, 3 in reading order (sorted desks). The numbers are not saved.
- `rows` in `settings.json` holds the text `class_storage.NEWER_VERSION`. Versions before the room editor stop at it and show an error. The 2025 version would not (from reading its code).
- **Old format:** if the header of `seating_arrangement.csv` is not `desk_row,desk_col,student_id` (with or without `angle`), the class is read as rows, columns and aisles from `settings.json`. `_desks_in_rows()` converts it, and the next save writes the new format. Old aisles become half a desk.
- Photos are not copied. Only their full paths are saved.
- `spreadsheet` in `settings.json`: `mark` is a hash of the spreadsheet content the class already has or the user refused. `rows` is what the file held when the app last wrote it or took it over, each row with the student's ID in the class (or null if unknown). A missing or senseless value is treated as unknown. Older versions drop the key when they save.
- Saving writes `.tmp` files first and replaces the old files when all are complete.
- Loading refuses a class with a damaged or missing file. Seating lines that fit no student or no free desk (also desks outside the room or on top of each other) are left out and logged. A class without any desk is refused. `MainWindow.confirm_ignored_seats()` then asks before the class is shown, also on a reload. "No" leaves the files as they are.
- **Leading zeros:** Excel turns the ID 00123 into 123. On loading, a student gets the zeros back if their seat still has the full ID. A student without a seat keeps the short one. Repeated or unclear IDs are not restored.
- **Deleting:** `class_storage.delete()` first renames the folder to `.deleted <number>`. Windows refuses that while a file is open, so then nothing is deleted. Files that cannot be removed afterwards are reported, and `remove_deleted()` tries again at the next start. A folder that is only a link is refused. `.deleted` folders are not listed as classes.
- `classroommaster.log` is overwritten at every start.

## How a class lives in memory

`ClassTab` holds these, which must always agree:

| Attribute | Content |
|---|---|
| `students` | student ID → `Student` |
| `room_size` | (depth, width) of the floor |
| `desks` | sorted list of (row, col) |
| `desk_angles` | desk → angle, only for desks that do not stand straight |
| `seating_arrangement` | desk → student ID |
| `view.desks` | a `DeskItem` per desk on the canvas (`RoomView`) |
| `spreadsheet` | `mark` and `rows` of the spreadsheet, see "Spreadsheet" |

1. **Open:** `MainWindow.open_class(folder)` goes to the open tab or creates `ClassTab(folder)`. That reads with `class_storage.load()`, calls `furnish()` and shows the desks with `RoomPanel.show_room()`. A desk is a square of 120 x 120 on the canvas, turned if it stands at an angle, with the name and photo upright. Photos are kept in memory at 300 pixels at most (`RoomView.photo()`).
2. **Seating:** `RoomView` only reports clicks, drops and "Remove from Seating Plan". Its signals pass row and col as `object`, because `int` would cut off fractions. `ClassTab` decides, and `change_seating()` remembers the old state, shows the new one and saves.
3. **Desks:** `RoomView` changes the desks itself and then emits `changed`. `ClassTab.take_over_room()` copies room size, desks, angles and seating back with `get_room()` and saves. So the canvas is the source there.
4. **Undo and redo:** `RoomView.history` and `RoomView.undone` hold up to 100 states (floor, desks with their student, angles). `remember()` adds one before each change and clears `undone`. Names, photos and the list of students are not in them, so a removed student leaves an empty desk. Repeats of a held arrow or R key share one entry (`with_held_key()`). Held Ctrl+Z or Ctrl+Y acts once. The history ends when the tab is closed or reloaded.
5. **Mouse:** "Move: Students" or "Desks" (`set_moving_desks()`) decides what dragging moves. `StudentList` and `RoomView` start a student drag, `RoomView` receives it, `ClassTab.drop_student()` seats or swaps. Drags from other programs are ignored. Desks are moved by Qt while the button is down, then `drop_desks()` snaps them into place.
   - Trap: a message box or another window can take the release of the mouse button. `focusOutEvent()` therefore sends the scene a made-up release. Without it Qt keeps the old start positions, and the next drag starts from there.
6. **Desk tools:** Layouts are put in the middle of the floor, which grows if needed. Copying another class reads its desks, angles and room size with `class_storage.load()`. Desks move in half desks (`shift()` in `room.py`), rotated ones in eighths of a desk (`room.FINE_STEP`). "Rotate" turns the selected desks around their middle by 15 degrees (`room.TURN`, `turned()`).
   - **Round arrow:** `RoomView.handle()` gives a `RotateHandle` for the selected desks, painted in `drawForeground()`. It is not an item of the scene. Dragging it runs `start_turning()`, `turn_to()` and `finish_turning()`. `room.nearest_turn()` gives the step of 15 degrees. While dragging, `DeskItem.show_at()` only shows the desks turned (`shown_angle`), their place and angle stay. On release, `rotate_selected()` does the change once. `stop_turning()` puts the desks back if something else happens.
7. **Zoom:** the whole class is fitted into the window until the user zooms (`RoomView.fitted`). "Whole Class" switches that on again. While students are moved only the part of the floor with desks is shown, otherwise the whole floor.
8. **Save:** almost every change calls `save_class_data()`, which uses `class_storage.save()`. Closing a tab saves again. Wrong data in memory reaches the disk at once.
9. **Changed by another program:** before saving, `save_class_data()` compares the files on disk (`class_storage.read_files()`) with what the tab last read or wrote. If they differ, `may_replace_changed_files()` decides. With nothing new in the app, the files are kept and `MainWindow.reload_class()` replaces the tab with a freshly loaded one. Otherwise, or if the files are damaged or missing, the user is asked. The reload waits until open dialogs are closed.
10. **PDF:** `ClassTab.export_to_pdf()` asks for the page with `PdfDialog`, then for the file. `pdf_seat_size()` gives the largest square seat that fits the page; "Automatic" takes the orientation where it is larger. `draw_plan()` draws only the part of the floor with desks: first all frames, rotated desks at their angle, then the contents, upright. A `SeatLayout` per desk finds the place of each, clear of the lines. Names are up to 14 pt, and `common_size()` gives most of them the same size. `Student.get_seat_name()` leaves out a preferred name that repeats the first name. Only the shapes of the photos are kept in memory, and each photo is loaded again just before it is drawn. The page choice is kept in `ClassTab.pdf_page` and not saved.

## Spreadsheet

`students.xlsx` is only a form to fill in. The class itself stays in the three files. The sheet is "Students", with instructions in row 1 and the titles in row 2.

- **New class:** `ExcelClassDialog` creates an empty form or takes a filled-in `.xlsx` or `.xlsm`. `MainWindow.new_class_from_excel()` creates a class in rows and columns from it. The class does not stay linked to the chosen file.
- **Open:** `ClassTab.open_spreadsheet()` first takes over unread changes and saves the class. It writes the file only if it differs from the class, and asks before that removes the user's own columns or sheets. Then Windows opens it. Excel locks the open file, so it cannot be replaced then.
- **Coming back:** when the window becomes active or another tab is chosen, `MainWindow.check_spreadsheet()` calls `ClassTab.check_spreadsheet()` for the tab on screen. A new hash means it was saved. If there are changes, one question lists them.
- **What counts as changed:** `spreadsheet.compare()` compares the file with `rows`, not with the class, so later changes made in the app are not taken back. If `rows` is unknown, it compares with the class and the question says so.
- **Who is who:** rows are matched to students by name, then student ID, then row (`_match()`). So sorting or pasting a new list does not move seats or photos to others. The ID of a student who is already in the class is not changed.
- **Import over a class:** the current spreadsheet is marked as seen, so its old students are not offered again.

## Import

`HTMLClassParser` finds tables with "Set Name:" or "Tutor List", reads the students, and matches photos by school ID.
`MainWindow._imported_students()` turns the columns into `Student` objects.
An imported class starts in rows and columns, as a new class does. Importing over a class replaces everything in it except its photo folder.
The exports also hold sensitive columns, such as health and SEND data. The app does not save those.

## Tests

`tests/conftest.py` gives every test an empty folder and replaces message boxes and the opening of Excel, so tests never touch real classes or wait for a click.

| File in `tests/` | Tests |
|---|---|
| `test_class_storage.py` | Reading and writing classes |
| `test_changed_elsewhere.py` | Files of an open class changed by another program |
| `test_class_tab.py`, `test_main_window.py`, `test_dialogs.py` | The window, the class tab, the dialogs |
| `test_room_view.py` | Layouts, the canvas, moving desks, zoom, undo and redo |
| `test_html_parser.py`, `test_pdf_export.py`, `test_student.py` | Import, PDF, student data |
| `test_spreadsheet.py` | The spreadsheet, and classes from Excel |
| `test_start.py` | Starting the program |
| `test_after_update.py` | The hook of the automatic check |
| `test_known_issues.py` | Tests of fixed bugs, by KI number |

- Tests of open bugs are marked `@known_issue` and are expected to fail. At present no test is marked.
- When a bug is fixed, its test is reported as `XPASS(strict)`. Remove the marker, and the test guards the fix.
- Bugs that crash the whole app are tested in a separate process.

## Automatic check

After a change to Python files the order is: **review, then the fixes, only then the tests, then the documentation.**

| Part | Role |
|---|---|
| `.claude/agents/code-reviewer.md` | Reviews the change, cannot edit |
| `.claude/agents/test-runner.md` | Runs the tests, explains failures, adds missing tests |
| `.claude/agents/docs-updater.md` | Brings these documents up to date |
| `.claude/hooks/after_update.py` | Reminds Claude of the next step |
| `.claude/settings.json` | Switches the hook on |
| `.claude/state/checked.json` | The last checked state |

The hook runs nothing itself. It does not count tests that began before the review was finished.
It only asks about changes made while Claude was working. **After changes in PyCharm, ask Claude for a check.**
