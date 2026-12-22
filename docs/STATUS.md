# Project status

**Last updated:** 2026-12-22

## In short

49 bugs are fixed in the code. There are no known open bugs.
The fixes are committed on the branch `fix-bugs-add-tests-and-docs`, but **not in the `.exe` files**.

**Do not rely on `ClassroomMaster.exe`.** The one here and the one in `dist/` date from 2025-09-03.
They contain none of the fixes, so they still have all the old bugs, including the ones that lose data.
Until you rebuild, start the app from the code: `.venv\Scripts\python.exe ClassroomMaster.py`

| | |
|---|---|
| Last commit | 2026-12-22, on the branch `fix-bugs-add-tests-and-docs`. `master` is still at 2025-09-03 (`a360faa`) |
| Tests | 313 pass, no expected failures |
| Open bugs | none known, see [KNOWN_ISSUES.md](KNOWN_ISSUES.md) |

## Is the data safe?

Much safer than before, when running from the code:

- A class with a damaged or missing file is not opened, and you are told why.
- Old files are replaced only when all new ones are complete.
- The app asks before a smaller grid takes a seat, before an import replaces a class, and before "Random Arrangement" replaces a seating plan.
- Files of an open class that Excel changed are not overwritten silently. If you did nothing new in the app, the class is loaded again. Otherwise the app asks, and "No" keeps the files.
- The app notices such changes only when it saves. An open tab does not show your Excel edits at once.
- An import in which no student name can be read is refused.

Excel removes leading zeros from student IDs ("00123" becomes "123"). The app now handles this:

- A student whose seat still has the full ID gets the zeros back.
- If seats in the file fit no student or no free seat, the app asks before it loads the class without them. "No" leaves the files as they are.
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
| Change the grid size | Works, asks before anyone loses a seat |
| Aisles between seats | Works |
| Student photos, auto-assign from a folder | Works |
| Import from HTML (Set List, Tutor List) | Works for the current school exports |
| Export to PDF | Works. Long names get a smaller font. Very long ones can end in three dots |
| Automatic saving | Works |
| Editing class files in Excel | The app no longer overwrites them silently. Leading zeros are restored where a seat shows them (see above). The new questions are **not yet tried on screen** |

## Good to know

- Classes and the log are now kept next to the program, however it is started. If you move the program folder, you may have to assign photos again.
- Classes imported earlier keep their old names. Some imported names are now different (they are correct now), so importing such a class again creates a second class beside the old one.
- A trial run of the real program with made-up students (not shown on screen) went through without errors in the log. That was before the latest fixes (KI-41 to KI-49).
- Checked read-only on 2026-12-22: all 6 saved classes load without dropped seats, and the 7 school export files give the same groups and students as before.

## Next steps

1. Merge the branch `fix-bugs-add-tests-and-docs` into `master`.
2. Rebuild the `.exe` and try it (no `.exe` has been built from this code yet). It looks for `classes/` in its own folder, so put it where your classes are.
3. Try the visible program on Windows. It has not been tried since the latest fixes.
4. Try drag and drop with a real mouse.
5. Try the new questions: change a class file in Excel, then drag a student onto a seat and answer "No".

## Recent changes

Newest first. The `docs-updater` agent adds a line after each update.

- 2026-12-22: KI-41 to KI-49 fixed. No known open bugs. 313 tests pass.
- 2026-12-22: KI-38, KI-39 and KI-40 fixed. KI-49 found. 275 tests pass, 10 expected failures.
- 2026-12-22: KI-01 to KI-37 fixed. Drag and drop added, aisles finished, new `class_storage.py`. KI-38 to KI-48 found. 245 tests pass, 12 expected failures.
- 2026-12-22: Aisles checked again. 7 tests added, KI-36 and KI-37 found, KI-01, KI-03 and KI-13 reach further than first noted. No app code changed.
- 2026-12-22: First full code review, 108 tests, three checking agents with a hook, this documentation, `.gitignore` for pupils' data, requirements files. No app code changed.
- Not dated: Aisles between seats added in `ClassTab.py` (not committed).
- 2025-09-03: Opening a class fixed, better PDF file names, clean-up (`a360faa`).
- 2025-09-02: Class size and top margin in the PDF, button to unseat a student, PDF export fix, Tutor List import, grid size kept when reopening.
- 2025-08-30: Better seating logic.
- 2025-08-29: Better saving, photos matched by student ID.
- 2025-08-28: First version.
