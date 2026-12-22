"""Starting the program, in a separate process because it redirects all output to its log."""
import os
import subprocess
import sys

import pytest

from conftest import PROJECT


def start(data_folder, working_folder):
    """Start the program, close it at once, and return the texts of its error messages."""
    code = (
        "import sys\n"
        f"sys.path.insert(0, {str(PROJECT)!r})\n"
        "from PyQt5.QtWidgets import QApplication, QMessageBox\n"
        "QApplication.exec_ = staticmethod(lambda: 0)\n"
        "QMessageBox.critical = staticmethod(lambda parent, title, text: print(text, file=sys.__stdout__, flush=True))\n"
        "import class_storage\n"
        f"assert str(class_storage.data_folder()) == {str(data_folder)!r}\n"
        "import ClassroomMaster\n"
        "ClassroomMaster.main()\n"
    )
    result = subprocess.run([sys.executable, "-B", "-c", code], cwd=working_folder, capture_output=True, text=True,
                            timeout=60, env={**os.environ, "CLASSROOMMASTER_DATA": str(data_folder)})
    return result.stdout


def test_start_writes_only_to_the_data_folder(tmp_path):
    for name in ("data", "elsewhere"):
        (tmp_path / name).mkdir()
    assert start(tmp_path / "data", tmp_path / "elsewhere") == ""
    assert sorted(os.listdir(tmp_path / "data")) == ["classes", "classroommaster.log"]
    assert os.listdir(tmp_path / "elsewhere") == []
    assert "Application window should now be visible" in (tmp_path / "data/classroommaster.log").read_text(encoding="utf-8")


def test_start_tells_the_user_when_the_folder_cannot_be_used(tmp_path):
    (tmp_path / "file").write_text("no folder can be created in here", encoding="utf-8")
    assert "must be allowed to write in its folder" in start(tmp_path / "file", tmp_path)


@pytest.mark.parametrize("path", ["classes - Copy/A/students.csv", "classes_backup/A/settings.json",
                                  "dist - Copy/classes/A/students.csv", "old TEST DATA/list.csv",
                                  "Copy of Set List.html", "Copy of Tutor List_files/101.jpg"])
def test_git_ignores_copies_of_the_real_data(path):
    if not (PROJECT / ".git").exists():
        pytest.skip("not a git repository")
    # Only asks about the made-up path, which does not have to exist.
    assert subprocess.run(["git", "check-ignore", "-q", "--no-index", path], cwd=PROJECT).returncode == 0
