# ClassroomMaster

PyQt5 desktop app (Windows) for teachers: classes, students with photos, seating plans, PDF export.
Read `docs/STATUS.md` first. Structure: `docs/ARCHITECTURE.md`. Bugs: `docs/KNOWN_ISSUES.md`.

## Commands

- Run the app: `.venv/Scripts/python.exe ClassroomMaster.py`
- Run the tests: `.venv/Scripts/python.exe -m pytest -q` (after a change only in step 3 below)
- Install: `.venv/Scripts/python.exe -m pip install -r requirements-dev.txt`

Use `.venv` (Python 3.11). PyQt5 does not load in the global Python 3.14 on this machine.

## Real pupils' data

`classes/`, `dist/`, `TEST DATA/`, `Set List*`, `Tutor List*`, the PDFs and the log hold real names, photos and health or SEND data.
Never commit them, quote them or copy them into tests or docs.
The app saves in `classes/` next to the program. To try it out, set the environment variable `CLASSROOMMASTER_DATA` to an empty folder first: it then saves there instead. The tests do this in `tests/conftest.py`.

## After every update

A hook (`.claude/hooks/after_update.py`) asks for this when Python files changed while you were working. For changes made elsewhere, such as in PyCharm, do it when the user asks for a check. One step after the other, never in parallel:

1. **Review.** Run `code-reviewer` on the changed files and wait for its report. Tell it where the changes began: `commit` in `.claude/state/checked.json`. Changes that are already committed are then reviewed too.
2. **Fix.** Implement every point under "Must fix". Check each one in the code first: the reviewer only reads and can be wrong. If a point is no problem, note why. If a fix needs a decision from the user, ask them and wait. Do not fix "Older problems".
3. **Test.** Only now run `test-runner`. Tell it each point and what you did about it, the older problems and the same commit. If a test fails because of the change, fix that and run `test-runner` again.
4. **Document.** Run `docs-updater` with the results of all steps and the same commit.

If anything besides the fixes changes after the review, start again at step 1.

A finished check accepts all code in this folder, so only one session at a time may change it. If the user does not want the check: `python .claude/hooks/after_update.py --remember`.

Run no tests before step 3, not with pytest directly either, unless the user asks for it.

## Rules for the code

- An exception inside a Qt slot or event handler ends the whole app.
- Almost every action saves at once, so wrong data in memory reaches the disk immediately.
- A bug fix removes the matching `@known_issue` marker in `tests/test_known_issues.py`.
