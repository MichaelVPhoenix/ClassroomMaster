# Project status

**Last updated:** 2026-12-22

## In short

The room editor is built: "Edit Room" places desks freely, for example in islands. The room now has a size of its own, and the PDF export asks for the page.
Desks can be rotated in steps of 15 degrees.
All of this is in both `ClassroomMaster.exe` files (here and in `dist/`), built on 2026-12-22 at 23:20. So are the larger and better placed names in the PDF.

49 bugs are fixed. There are no known open bugs.

**The new version converts a class to a new file format as soon as you open and close it.**
After that, older versions cannot open some or all classes. To go back, use a program and the classes saved with it. Both are here and in `dist/`:

| Program | What it cannot open | Classes from just before the next version |
|---|---|---|
| `ClassroomMaster_old_2026-12-22_22-40.exe` (smaller names in the PDF) | none, the format is the same | not needed |
| `ClassroomMaster_old_2026-12-22_21-43.exe` (no rotating) | classes with a rotated desk, or one between two steps | `classes_backup_2026-12-22_22-45` |
| `ClassroomMaster_old_2026-12-22.exe` (no room editor) | all classes in the new format | `classes_backup_2026-12-22` |

The last two show an error then and change nothing. Changes made after a backup are not in it.

**Do not start `ClassroomMaster_old_2025-09-03.exe`.** Those are backups of the old version, with all the old bugs.
They must never open a converted class. From reading their code (not tried): they do not refuse it,
and may save a file that the new version then refuses to read.
Delete them when the new one has proved itself.

| | |
|---|---|
| Last update on `master` | 2026-12-22 |
| Tests | 497 pass, no expected failures |
| Open bugs | none known, see [KNOWN_ISSUES.md](KNOWN_ISSUES.md) |

## Is the data safe?

Much safer than before, when running from the code:

- A class with a damaged or missing file is not opened, and you are told why.
- Old files are replaced only when all new ones are complete.
- The app asks before removing desks or a new layout takes a seat, before an import replaces a class, and before "Random Arrangement" replaces a seating plan.
- Files of an open class that Excel changed are not overwritten silently. If you did nothing new in the app, the class is loaded again. Otherwise the app asks, and "No" keeps the files.
- The app notices such changes only when it saves. An open tab does not show your Excel edits at once.
- An import in which no student name can be read is refused.

Excel removes leading zeros from student IDs ("00123" becomes "123"). The app now handles this:

- A student whose seat still has the full ID gets the zeros back.
- If seats in the file fit no student or no free desk, the app asks before it loads the class without them. "No" leaves the files as they are.
- Limit: a student without a seat keeps the shortened ID, so a photo named after the full ID is not matched. If several students have the same ID, it is not restored.
- It is still safest to import the `student_id` column as text in Excel.

## Features

| Feature | State |
|---|---|
| Create, open, rename, delete classes | Works. If a file of the class is open in Excel, nothing is deleted and you are told why |
| Add, edit, remove students | Works |
| Seat by clicking, swap, unseat (button or right-click) | Works |
| Drag and drop | New. Tested with simulated mouse events, **not yet with a real mouse** |
| Random arrangement | Works, asks before replacing a seating plan |
| Room editor ("Edit Room") | New. Layouts (rows, pairs, islands of 4 or 6, U-shape), copying another class's room, moving, adding and removing desks, undo. Asks before anyone loses a seat. Tested automatically, and in the `.exe` with made-up students (layout, "Done"). **Dragging desks is not yet tried with a real mouse** |
| Rotated desks | New. "Rotate Left" and "Rotate Right" (keys Shift+R and R) turn the selected desks together by 15 degrees, so an island keeps its shape. Refused if other desks are in the way or the room is too small. At a wall the desks move inwards. Undo covers it. Rotated desks move in steps of an eighth of a desk. Tested automatically, and in the `.exe` with made-up students. **Not yet tried with a real mouse** |
| Room size | New. Width and depth from 1 to 50 desks, set in the room editor. Desks stop at the walls. A smaller room moves the desks inside, or is refused if they do not fit. The class tab and the PDF show only the part with desks. Tested automatically and in the `.exe`, not tried by hand |
| Grid size boxes and "Aisle Settings" | Removed, the room editor replaces them. New classes and imports still start with rows and columns |
| Seat numbers | 1, 2, 3 in reading order (before: "2-3") |
| Student photos, auto-assign from a folder | Works |
| Import from HTML (Set List, Tutor List) | Works for the current school exports |
| Export to PDF | Works. First asks for the page (automatic, portrait or landscape; A4 or A3), tested automatically and in the `.exe`. New: larger names (up to 14 pt, the same size for most), in the middle of the desk or below the photo, clear of the lines, also in rotated desks. A preferred name that only repeats the first name is left out. Long names get a smaller font and can take space from the photo. Very long ones can end in three dots. Tested automatically, and pages exported with the `.exe` and made-up classes looked right. **Not yet printed on paper, or tried with your classes** |
| Automatic saving | Works |
| Editing class files in Excel | The app no longer overwrites them silently. Leading zeros are restored where a seat shows them (see above). The new questions are **not yet tried on screen** |

## Good to know

- Classes and the log are now kept next to the program, however it is started. So the `.exe` here and the one in `dist/` show different classes. If you move the program folder, you may have to assign photos again.
- Classes imported earlier keep their old names. Some imported names are now different (they are correct now), so importing such a class again creates a second class beside the old one.
- Seats on the screen are now square, as in the PDF.
- Names and photos stay upright on rotated desks. They get less space there, so long names get smaller.
- With many photos the PDF export takes a little longer than before: about 3 seconds for 30 large photos (1.6 before).
- Seat numbers still go by place, top to bottom. In a slanted island their order can look unusual.
- Old classes are converted when saved. Their aisles become half a desk wide, somewhat wider than before.
- Importing over a class still replaces its room, after a question.
- One desk far from the others makes all seats in the PDF smaller, because the page covers the whole distance.
- The page choice for the PDF is remembered while the class tab is open. It is not saved.
- A trial run of the real program with made-up students (not shown on screen) went through without errors in the log. That was before the latest fixes (KI-41 to KI-49) and before the room editor.
- Checked read-only with the rotating code: all 6 saved classes load completely (86 of 86 seats), 5 of them still in the old format.
- Pictures of the editor, the class tab and a PDF with made-up students and rotated desks looked right.
- Checked earlier on 2026-12-22: the 7 school export files give the same groups and students as before.

## Next steps

1. Export one of your classes to PDF and print it, to check the names.
2. Try the room editor (also rotating and the room size), the PDF page window and drag and drop with a real mouse.
3. Try the new questions: change a class file in Excel, then drag a student onto a seat and answer "No".
4. Load classes directly from iSAMS: see [ISAMS_PLAN.md](ISAMS_PLAN.md). First send the questions in it to the school's iSAMS administrator.

## Recent changes

Newest first. The `docs-updater` agent adds a line after each update.

- 2026-12-22: `.exe` with the larger names in the PDF built and put in place. Tried in a real window with made-up students: import, an old class with room change and PDF, rotated desks with photos and PDF. No app code changed.
- 2026-12-22: Names in the PDF are larger and placed better, also in rotated desks. New file `pdf_seat.py`. 497 tests pass.
- 2026-12-22: `.exe` with rotating built and put in place. Tried in a real window with made-up students: import, opening an old class and one with rotated desks, rotating with button and key, PDF. The `.exe` before it refuses a class with rotated desks and leaves its files alone. Both `classes` folders backed up first. No app code changed.
- 2026-12-22: Desks can be rotated in steps of 15 degrees. Seats on screen are square now. 446 tests pass.
- 2026-12-22: `.exe` with the room editor, room size and PDF page choice built and put in place. Tried in a real window with made-up students: import, opening an old class, Edit Room, PDF. Both `classes` folders backed up first. No app code changed.
- 2026-12-22: Room size (up to 50 desks) and a choice of PDF page added. 397 tests pass.
- 2026-12-22: Room editor added, with a new file format for desks. Replaces grid size boxes and aisles. 363 tests pass.
- 2026-12-22: New `.exe` built and put in place. Tried in a real window with made-up students: import, opening, Random Arrangement, PDF. Plan for iSAMS written. No app code changed.
- 2026-12-22: KI-41 to KI-49 fixed. No known open bugs. 313 tests pass.
- 2026-12-22: KI-38, KI-39 and KI-40 fixed. KI-49 found. 275 tests pass, 10 expected failures.
- 2026-12-22: KI-01 to KI-37 fixed. Drag and drop added, aisles finished, new `class_storage.py`. KI-38 to KI-48 found. 245 tests pass, 12 expected failures.
- 2026-12-22: Aisles checked again. 7 tests added, KI-36 and KI-37 found, KI-01, KI-03 and KI-13 reach further than first noted. No app code changed.
- 2026-12-22: First full code review, 108 tests, three checking agents with a hook, this documentation, `.gitignore` for pupils' data, requirements files. No app code changed.
- Not dated: Aisles between seats added in `ClassTab.py`.
- 2025-09-03: Opening a class fixed, better PDF file names, clean-up (`a360faa`).
