# Project status

**Last updated:** 2026-12-24

## In short

**Newest: a round arrow to rotate desks, and an n-shape layout.** Under "Move: Desks", drag the arrow above the selected desks to turn them in steps of 15 degrees.
The new "n-shape" layout is open at the bottom. "Islands of 6" is no longer offered. Saved classes keep their desks.
It is on the branch `rotate-handle`, **not yet in `master`**. `ClassroomMaster.exe` has it.
It is tested automatically, **not yet tried with a real mouse**.

**Before that: classes from Excel.** "New Class from Excel" makes a class from a spreadsheet, and "Open Spreadsheet" lets you change the students of any class in Excel.
It is in `master` and in `ClassroomMaster.exe`.
It is tested automatically and was checked with the real Excel and made-up students.

**Also new:** the room is now part of the class window.
The "Edit Room" button and its window are gone. "Move: Students | Desks" above the room decides what dragging moves.
There are now "Undo" and "Redo" (Ctrl+Z, Ctrl+Y) and a zoom.
It is tested automatically, **not yet tried by hand**.

`ClassroomMaster.exe` (here and in `dist/`) has all of this. It was built on 2026-12-24 at 01:35 from the code on the branch `rotate-handle`.
It was tried in a real window with made-up classes, with no errors in the log: HTML import, opening an old class, random arrangement,
layout, room size, adding, moving and rotating desks, undo and redo, zoom, PDF and closing.
The desk was dragged with mouse messages sent to the window. **A real mouse, and dragging students, are not yet tried in the `.exe`.**

49 bugs are fixed. There are no known open bugs.

**The new version converts a class to a new file format as soon as you open and close it.**
After that, older versions cannot open some or all classes. To go back, use a program and the classes saved with it. Both are here and in `dist/`:

| Program | What it cannot open | Classes from just before the next version |
|---|---|---|
| `ClassroomMaster_old_2026-12-24_01-05.exe` (no round arrow, no n-shape) | none, the format is the same | not needed |
| `ClassroomMaster_old_2026-12-23_17-34.exe` (no Excel) | none, but it forgets what the app knew about a spreadsheet | not needed |
| `ClassroomMaster_old_2026-12-22_23-20.exe` ("Edit Room" window) | none, the format is the same | not needed |
| `ClassroomMaster_old_2026-12-22_22-40.exe` (smaller names in the PDF) | none, the format is the same | not needed |
| `ClassroomMaster_old_2026-12-22_21-43.exe` (no rotating) | classes with a rotated desk, or one between two steps | `classes_backup_2026-12-22_22-45` |
| `ClassroomMaster_old_2026-12-22.exe` (no room editor) | all classes in the new format | `classes_backup_2026-12-22` |

The last two show an error then and change nothing. Changes made after a backup are not in it.
`dist/classes` was also backed up before the last three `.exe` files, as `dist/classes_backup_2026-12-23_17-37`, `dist/classes_backup_2026-12-24_01-06` and `dist/classes_backup_2026-12-24_01-37`.

**Do not start `ClassroomMaster_old_2025-09-03.exe`.** Those are backups of the old version, with all the old bugs.
They must never open a converted class. From reading their code (not tried): they do not refuse it,
and may save a file that the new version then refuses to read.
Delete them when the new one has proved itself.

| | |
|---|---|
| Last update on `master` | 2026-12-24 (classes from Excel) |
| Tests | 702 pass, no failures (on `rotate-handle`, with the round arrow and the n-shape) |
| Open bugs | none known, see [KNOWN_ISSUES.md](KNOWN_ISSUES.md) |

## Is the data safe?

Much safer than before, when running from the code:

- A class with a damaged or missing file is not opened, and you are told why.
- Old files are replaced only when all new ones are complete.
- The app asks before removing desks or a new layout takes a seat, before an import replaces a class, and before "Random Arrangement" replaces a seating plan.
- "Undo" takes back changes of desks and seating while the class is open. It does not cover adding, editing or removing students.
- Files of an open class that Excel changed are not overwritten silently. If you did nothing new in the app, the class is loaded again. Otherwise the app asks, and "No" keeps the files.
- The app notices such changes only when it saves. An open tab does not show your Excel edits at once.
- An import in which no student name can be read is refused.
- The spreadsheet `students.xlsx` of a class changes nothing on its own. After you save it in Excel, the app lists the new, changed and removed students. "No" leaves the class as it is.
- The spreadsheet holds real names and photo paths. `.gitignore` keeps `*.xlsx` and `*.xlsm` out of git. An empty form that you save elsewhere, for example in Documents, holds real names once you fill it in.

Excel removes leading zeros from student IDs ("00123" becomes "123"). The app now handles this:

- A student whose seat still has the full ID gets the zeros back.
- If seats in the file fit no student or no free desk, the app asks before it loads the class without them. "No" leaves the files as they are.
- Limit: a student without a seat keeps the shortened ID, so a photo named after the full ID is not matched. If several students have the same ID, it is not restored.
- It is still safest to import the `student_id` column as text in Excel.

## Features

| Feature | State |
|---|---|
| Create, open, rename, delete classes | Works. If a file of the class is open in Excel, nothing is deleted and you are told why |
| Add, edit, remove students | Works. A student needs only one of name, surname or preferred name |
| New class from Excel | New. Home tab or File menu. Create an empty spreadsheet or choose a filled-in one, then name the class. Columns: Name, Surname, Preferred Name, Photo Path (optional), Student ID. Similar titles from school lists are understood. Tested automatically |
| Open Spreadsheet | New. In every class, also imported and older ones. Writes `students.xlsx` into the class folder, or brings it up to date, and opens it. Saved changes are listed with one question when you come back. Students keep seats and photos, also in sorted or pasted lists. Tested automatically, and with the real Excel 16 and made-up students |
| Seat by clicking, swap, unseat (button or right-click) | Works |
| Drag and drop | Tested with simulated mouse events, **not yet with a real mouse** |
| Random arrangement | Works, asks before replacing a seating plan |
| Desks ("Move: Desks") | Part of the class window. Layouts (rows, pairs, islands of 4, U-shape, n-shape), copying another class's room, moving, adding and removing desks. Every change is saved at once, there is no "Done" or "Cancel". Asks before anyone loses a seat. Choosing a student in the list goes back to "Students". Tested automatically. **Not yet tried by hand** |
| Undo and Redo | New. "Undo" (Ctrl+Z) and "Redo" (Ctrl+Y) cover desks, room size, seating and "Random Arrangement", up to 100 steps, while the class is open. Holding the keys is one step. They do not cover adding, editing or removing students, and never bring back a removed student. A new change clears "Redo". Tested automatically |
| Zoom | New. Slider, "-", "+", Ctrl + mouse wheel and "Whole Class", below the room. The whole class fits into the window at the start and after resizing, until you zoom yourself. Tested automatically |
| Rotated desks | "Rotate Left" and "Rotate Right" (keys Shift+R and R) turn the selected desks together by 15 degrees, so an island keeps its shape. Refused if other desks are in the way or the room is too small. At a wall the desks move inwards. Rotated desks move in steps of an eighth of a desk. Tested automatically. **Not yet tried with a real mouse** |
| Round arrow to rotate | New. Selected desks get a frame with a round arrow above it, as in PowerPoint. Dragging it turns them together in steps of 15 degrees. The class changes when you let go, and "Undo" takes it back in one step. Without enough space the frame turns red, a message says why, and the desks go back. The arrow has the same size at every zoom. Without space above, it is below or on the desks. Tested automatically, and pictures of the window were checked. **Not yet tried with a real mouse** |
| Room size | Width and depth from 1 to 50 desks, set with the desk tools. Desks stop at the walls. A smaller room moves the desks inside, or is refused if they do not fit. While you move students, and in the PDF, only the part with desks is shown. Tested automatically, not tried by hand |
| Grid size boxes and "Aisle Settings" | Removed. New classes and imports still start with rows and columns |
| Seat numbers | 1, 2, 3 in reading order |
| Names on the screen | New. Placed in the same way as in the PDF. A preferred name that only repeats the first name is left out |
| Student photos, auto-assign from a folder | Works |
| Import from HTML (Set List, Tutor List) | Works for the current school exports |
| Export to PDF | Works. First asks for the page (automatic, portrait or landscape; A4 or A3), tested automatically and in the `.exe`. New: larger names (up to 14 pt, the same size for most), in the middle of the desk or below the photo, clear of the lines, also in rotated desks. A preferred name that only repeats the first name is left out. Long names get a smaller font and can take space from the photo. Very long ones can end in three dots. Tested automatically, and pages exported with the `.exe` and made-up classes looked right. **Not yet printed on paper, or tried with your classes** |
| Automatic saving | Works |
| Editing class files in Excel | The app no longer overwrites them silently. Leading zeros are restored where a seat shows them (see above). The new questions are **not yet tried on screen** |

## Good to know

- Spreadsheet: leave the column "Student ID" as it is. If a row has no ID, clearing its photo path or preferred name can be ignored.
- Spreadsheet: a student typed over another with the same first name or surname counts as a correction and keeps the seat. The question shows "old name → new name", so read it.
- Spreadsheet: if you added columns or sheets of your own, the app asks before writing the file again without them.
- Spreadsheet: while Excel has the file open, the app cannot bring it up to date. Close it in Excel and click "Open Spreadsheet" again. Changes you save there are still read.
- An older `.exe` that saves a class forgets what the app knew about its spreadsheet. If the two then differ, the new version says it does not know which is newer, and "No" is preselected.
- Classes and the log are now kept next to the program, however it is started. So the `.exe` here and the one in `dist/` show different classes. If you move the program folder, you may have to assign photos again.
- Classes imported earlier keep their old names. Some imported names are now different (they are correct now), so importing such a class again creates a second class beside the old one.
- Seats on the screen are now square, as in the PDF.
- Round arrow: at a small zoom it can cover the middle of the desk in the row above, for example at 33%, which shows a whole room of 16 x 10 desks. A click there selects that desk, but dragging there turns the selected desks.
- Names and photos stay upright on rotated desks. They get less space there, so long names get smaller.
- With many photos the PDF export takes a little longer than before: about 3 seconds for 30 large photos (1.6 before).
- Seat numbers still go by place, top to bottom. In a slanted island their order can look unusual.
- Old classes are converted when saved. Their aisles become half a desk wide, somewhat wider than before.
- Importing over a class still replaces its room, after a question.
- One desk far from the others makes all seats in the PDF smaller, because the page covers the whole distance.
- The page choice for the PDF is remembered while the class tab is open. It is not saved.
- A trial run of the real program with made-up students (not shown on screen) went through without errors in the log. That was before the latest fixes (KI-41 to KI-49) and before desks could be placed freely.
- Checked with the Excel feature: all 6 saved classes open with all students and seats. They were opened read-only, and no file changed.
- A class saved without a room size gets one when it is opened, with free space around the desks. It is written with the next save, which includes closing the class.
- The window needs at least 849 pixels in width.
- Speed, measured with made-up data: opening 30 students with large photos takes 3.4 seconds. Moving a student or a desk step takes about 16 ms or less. With 400 desks some steps take 0.1 to 0.45 seconds. With 400 desks, each step of turning with the round arrow takes less than 50 ms.
- Checked earlier on 2026-12-22: the 7 school export files give the same groups and students as before.

## Next steps

1. Try the round arrow and the n-shape with a real mouse in the new `.exe`. Then merge `rotate-handle` into `master`.
2. Try "Open Spreadsheet" and "New Class from Excel" yourself.
3. Export one of your classes to PDF and print it, to check the names.
4. Try the new class window with a real mouse: both "Move" modes, rotating, room size, Undo and Redo, zoom, drag and drop, and the PDF page window.
5. Try the new questions: change a class file in Excel, then drag a student onto a seat and answer "No".
6. Load classes directly from iSAMS: see [ISAMS_PLAN.md](ISAMS_PLAN.md). First send the questions in it to the school's iSAMS administrator.

## Recent changes

Newest first. The `docs-updater` agent adds a line after each update.

- 2026-12-24: `.exe` with the round arrow and the n-shape built and put in place. Tried in a real window with made-up students: n-shape, turning a desk with the arrow, Undo, moving desks, import, Excel, PDF. No code changed.
- 2026-12-24: Selected desks can be rotated by dragging a round arrow. New layout "n-shape", "Islands of 6" removed. New file `RotateHandle.py`. 702 tests pass.
- 2026-12-24: `.exe` with classes from Excel built and put in place. Tried in a real window with made-up students: a new class from a spreadsheet, Open Spreadsheet, changes saved in the real Excel and taken over, import, desks, PDF. No code changed.
- 2026-12-24: Classes from Excel added: "New Class from Excel" and "Open Spreadsheet". New files `spreadsheet.py` and `ExcelClassDialog.py`, new dependency `openpyxl`. 652 tests pass.
- 2026-12-23: `.exe` with the room in the class window built and put in place. Tried in a real window with made-up classes, no errors in the log. No code changed.
- 2026-12-23: The room is part of the class window. "Edit Room" is gone. Undo, Redo and zoom added. 547 tests pass.
- 2026-12-22: `.exe` with the larger names in the PDF built and put in place. Tried in a real window with made-up students: import, an old class with room change and PDF, rotated desks with photos and PDF. No app code changed.
- 2026-12-22: Names in the PDF are larger and placed better, also in rotated desks. New file `pdf_seat.py`. 497 tests pass.
- 2026-12-22: `.exe` with rotating built and put in place. Tried in a real window with made-up students: import, opening an old class and one with rotated desks, rotating with button and key, PDF. The `.exe` before it refuses a class with rotated desks and leaves its files alone. Both `classes` folders backed up first. No app code changed.
- 2026-12-22: Desks can be rotated in steps of 15 degrees. Seats on screen are square now. 446 tests pass.
- 2026-12-22: `.exe` with the room editor, room size and PDF page choice built and put in place. Tried in a real window with made-up students: import, opening an old class, Edit Room, PDF. Both `classes` folders backed up first. No app code changed.
- 2026-12-22: Room size (up to 50 desks) and a choice of PDF page added. 397 tests pass.
- 2026-12-22: Room editor added, with a new file format for desks. Replaces grid size boxes and aisles. 363 tests pass.
- 2026-12-22: New `.exe` built and put in place. Tried in a real window with made-up students: import, opening, Random Arrangement, PDF. Plan for iSAMS written. No app code changed.
- 2026-12-22: KI-41 to KI-49 fixed. No known open bugs. 313 tests pass.
