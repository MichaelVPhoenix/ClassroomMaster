# How the project is built

A PyQt5 desktop app without a database or network access. Each class is a folder with three small files.

## Files

| File | What it does |
|---|---|
| `ClassroomMaster.py` | Starts the app: logging, colours, main window |
| `MainWindow.py` | Window, menu and tabs. Creates, opens, deletes and imports classes |
| `WelcomeTab.py` | Home tab: quick actions and class cards |
| `ClassTab.py` | One tab per class: student list, seat grid, aisles, photos, PDF export |
| `SeatWidget.py` | One seat: draws the photo and name, reports clicks, drags and drops |
| `class_storage.py` | Reads and writes classes. Decides folders and checks names |
| `Student.py` | The data of one student |
| `StudentDialog.py`, `NewClassDialog.py`, `ImportClassDialog.py`, `HelpDialog.py` | The dialogs |
| `html_parser.py` | Reads classes, students and photos from the school's HTML exports |
| `ClassroomMaster.spec` | PyInstaller settings for building the `.exe` |

```
ClassroomMaster -> MainWindow -> WelcomeTab
                              -> ClassTab -> SeatWidget, StudentDialog -> Student
                              -> NewClassDialog, HelpDialog
                              -> ImportClassDialog -> html_parser
MainWindow, WelcomeTab, ClassTab, NewClassDialog -> class_storage
```

## Saved data

`classes/` and the log are next to the program (the `.py` files or the `.exe`), wherever it is started from.
The environment variable `CLASSROOMMASTER_DATA` names another folder. `class_storage.data_folder()` decides.

```
classes/<class name made safe for Windows, with " (2)" and so on if taken>/
    settings.json             class_name, rows, cols, photo_folder_path, aisle_after_cols, aisle_after_rows
    students.csv              student_id, name, surname, preferred_name, photo_path
    seating_arrangement.csv   row, col, student_id
```

- **The folder identifies a class, not the name.** Two classes may have the same name. Lists then show the folder too.
- Rows, columns and aisles are counted from 0 in the files. The screen counts from 1.
- Photos are not copied. Only their full paths are saved.
- Saving writes `.tmp` files first and replaces the old files when all are complete.
- Loading refuses a class with a damaged or missing file. Seating lines that fit no student or no free seat are left out and logged. `MainWindow.confirm_ignored_seats()` then asks before the class is shown, also on a reload. "No" leaves the files as they are.
- **Leading zeros:** Excel turns the ID 00123 into 123. On loading, a student gets the zeros back if their seat still has the full ID. A student without a seat keeps the short one. Repeated or unclear IDs are not restored.
- **Deleting:** `class_storage.delete()` first renames the folder to `.deleted <number>`. Windows refuses that while a file is open, so then nothing is deleted. Files that cannot be removed afterwards are reported, and `remove_deleted()` tries again at the next start. A folder that is only a link is refused. `.deleted` folders are not listed as classes.
- `classroommaster.log` is overwritten at every start.

## How a class lives in memory

`ClassTab` holds three things that must always agree:

| Attribute | Content |
|---|---|
| `students` | student ID → `Student` |
| `seating_arrangement` | (row, col) → student ID |
| `seat_widgets` | (row, col) → `SeatWidget` on the screen |

1. **Open:** `MainWindow.open_class(folder)` goes to the open tab or creates `ClassTab(folder)`. That reads with `class_storage.load()` and builds the grid with `rebuild_grid()`.
2. **Change:** `SeatWidget` only reports (clicked, student dropped, remove). `ClassTab` decides what happens.
3. **Drag and drop:** `StudentList` and `SeatWidget` start the drag, `SeatWidget` receives it, `ClassTab.drop_student()` seats or swaps. Drags from other programs are ignored.
4. **Save:** almost every change calls `save_class_data()`, which uses `class_storage.save()`. Closing a tab saves again. There is no undo, so wrong data in memory reaches the disk at once.
5. **Changed by another program:** before saving, `save_class_data()` compares the files on disk (`class_storage.read_files()`) with what the tab last read or wrote. If they differ, `may_replace_changed_files()` decides. With nothing new in the app, the files are kept and `MainWindow.reload_class()` replaces the tab with a freshly loaded one. Otherwise, or if the files are damaged or missing, the user is asked. The reload waits until open dialogs are closed.

With aisles, the position on the screen differs from the seat number. `_col_to_grid_col()` and `_row_to_grid_row()` convert between them.

## Import

`HTMLClassParser` finds tables with "Set Name:" or "Tutor List", reads the students, and matches photos by school ID.
`MainWindow._imported_students()` turns the columns into `Student` objects.
Importing over a class replaces everything in it except its photo folder.
The exports also hold sensitive columns, such as health and SEND data. The app does not save those.

## Tests

`tests/conftest.py` gives every test an empty folder and replaces message boxes, so tests never touch real classes or wait for a click.

| File in `tests/` | Tests |
|---|---|
| `test_class_storage.py` | Reading and writing classes |
| `test_changed_elsewhere.py` | Files of an open class changed by another program |
| `test_class_tab.py`, `test_main_window.py`, `test_dialogs.py` | The window, the class tab, the dialogs |
| `test_html_parser.py`, `test_pdf_export.py`, `test_student.py` | Import, PDF, student data |
| `test_start.py` | Starting the program |
| `test_after_update.py` | The hook of the automatic check |
| `test_known_issues.py` | One or more tests per bug |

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
