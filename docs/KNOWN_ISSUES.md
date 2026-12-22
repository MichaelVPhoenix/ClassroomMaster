# Known issues

No known open bugs (2026-12-22). The next new bug is KI-50.
Bugs have a test with the same number in `tests/test_known_issues.py`. Numbers are never reused.
The tests of KI-03, KI-07, KI-08, KI-33 and KI-36 were removed with the room editor: the grid size boxes and the aisle window they guarded no longer exist.
The fixes listed below are in the `.exe` files of 2026-12-22 (also in the backup of that day), not in the backups named `ClassroomMaster_old_2025-09-03.exe`.

## Open

None known.

| ID | Severity | Problem | Where | Fix or workaround |
|---|---|---|---|---|

## Limits of the fixes

- KI-49: a student without a seat keeps the ID that Excel shortened, so a photo named after the full ID is not matched. If several students have the same ID, it is not restored.
- KI-44: in very small seats a very long student name ends in three dots. In a 20 x 20 grid on A4 this starts at about 35 letters with a photo and 60 without. Rotated desks have less space: at 45 degrees it starts at about 30 letters there. At 30 desks across it can start below 20 letters, so it happens more often in large rooms. A class name too long for the smallest title font ends in three dots too.
- KI-41: if some files cannot be removed after deleting, the app says so and tries again at the next start. A class folder that is only a link is not deleted.

## Small observations, no test

- Without PyQt5 the app stops before it can show a message.

## Fixed

| ID | Problem | Fixed |
|---|---|---|
| KI-01 | Crash when a grid with aisles was rebuilt | 2026-12-22 |
| KI-02 | Aisles almost invisible in the PDF | 2026-12-22 |
| KI-03 | Old aisle numbers blocked "Apply" after the grid shrank | 2026-12-22 |
| KI-04 | A student stayed selected invisibly after a rebuild | 2026-12-22 |
| KI-05 | Renaming could delete another class | 2026-12-22 |
| KI-06 | A half loaded class was saved over the good files | 2026-12-22 |
| KI-07 | Typing "10" as the size unseated students | 2026-12-22 |
| KI-08 | A smaller grid unseated students without asking | 2026-12-22 |
| KI-09 | Right-click, "Remove Student" crashed the app | 2026-12-22 |
| KI-10 | Dropping text on a seat crashed the app | 2026-12-22 |
| KI-11 | Drag and drop was described but did not exist | 2026-12-22 |
| KI-12 | "Auto-assign" cleared photos it could not match | 2026-12-22 |
| KI-13 | Importing over a class kept the old seating and aisles | 2026-12-22 |
| KI-14 | A new class could take over another class's folder | 2026-12-22 |
| KI-15 | Opening a copied class folder saved over the original | 2026-12-22 |
| KI-16 | With two classes of one name, the wrong one could be opened or deleted | 2026-12-22 |
| KI-17 | Changing capitals in a class name deleted its folder | 2026-12-22 |
| KI-18 | An interrupted save left a damaged file | 2026-12-22 |
| KI-19 | A file saved by Excel as "CSV UTF-8" lost all seating | 2026-12-22 |
| KI-20 | A blank line in the seating file stopped the class loading | 2026-12-22 |
| KI-21 | A short line in the student file broke the tab | 2026-12-22 |
| KI-22 | Imported photos were not found from another folder | 2026-12-22 |
| KI-23 | Long names were cut off on seats with a photo | 2026-12-22 |
| KI-24 | Tall grids ran off the PDF page | 2026-12-22 |
| KI-25 | PDF export reported success without a file | 2026-12-22 |
| KI-26 | "Saved" appeared after a failed save | 2026-12-22 |
| KI-27 | Data and log went to the folder the app was started from | 2026-12-22 |
| KI-28 | A broken HTML file after a good one crashed the app | 2026-12-22 |
| KI-29 | beautifulsoup4 was missing and no requirements file existed | 2026-12-22, `requirements.txt` |
| KI-30 | A class name of only symbols got a new folder at every save | 2026-12-22 |
| KI-31 | Imported set names were cut or merged, tutor lists all called "Tutor" | 2026-12-22 |
| KI-32 | Nothing stopped pupils' data from being committed | 2026-12-22, `.gitignore` |
| KI-33 | The aisle dialog counted from 0 | 2026-12-22 |
| KI-34 | The Home tab showed only six classes | 2026-12-22 |
| KI-35 | Closed tabs stayed in memory | 2026-12-22 |
| KI-36 | The aisle dialog was wrong with one row or column | 2026-12-22 |
| KI-37 | Seat frames in the PDF were uneven and almost invisible | 2026-12-22 |
| KI-38 | Saving an open class silently overwrote changes made to its files in Excel | 2026-12-22 |
| KI-39 | "Random Arrangement" replaced the seating plan without asking | 2026-12-22 |
| KI-40 | An import with other column names skipped every student and could empty a class | 2026-12-22 |
| KI-41 | Deleting a class with a file open in Excel could delete some files and then fail | 2026-12-22 |
| KI-42 | Keys in the student list moved the highlight but not the selection | 2026-12-22 |
| KI-43 | One import column could be used for two kinds of name | 2026-12-22 |
| KI-44 | Long class and student names did not fit in the PDF | 2026-12-22 |
| KI-45 | "&" was missing in tab titles | 2026-12-22 |
| KI-46 | The Home tab showed "0 students" for a class without `students.csv` | 2026-12-22 |
| KI-47 | A tutor group's third table was skipped | 2026-12-22 |
| KI-48 | The import preview was cut off | 2026-12-22 |
| KI-49 | Excel removing leading zeros from IDs cost students their seats without a message | 2026-12-22 |
