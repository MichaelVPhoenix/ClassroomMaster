"""The hook that keeps the check after every update in its order (see CLAUDE.md)."""
import importlib.util
import io
import itertools
import json
import os
import shutil
import subprocess
import sys
import time

import pytest

from conftest import PROJECT

HOOK = PROJECT / ".claude" / "hooks" / "after_update.py"
if not HOOK.exists():
    pytest.skip("the check after every update was removed", allow_module_level=True)

_spec = importlib.util.spec_from_file_location("after_update", HOOK)
after_update = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(after_update)
real_head, now = after_update.head, time.time


@pytest.fixture(autouse=True)
def project(tmp_path, monkeypatch):
    """A project of its own with one file, checked at commit abc123."""
    monkeypatch.setattr(after_update, "ROOT", tmp_path)
    monkeypatch.setattr(after_update, "STATE", tmp_path / ".claude" / "state" / "checked.json")
    monkeypatch.setattr(after_update, "head", lambda: "abc123")
    monkeypatch.setattr(sys, "argv", [str(HOOK)])
    change("x = 0\n")


def change(code, name="app.py"):
    file = after_update.ROOT / name
    file.parent.mkdir(exist_ok=True)
    file.write_bytes(code.encode("utf-8"))


def saved():
    return json.loads(after_update.STATE.read_text(encoding="utf-8"))


@pytest.fixture
def session(monkeypatch, capsys):
    """session(id) is a Claude session. Its events reach the hook like those from Claude Code."""
    clock = itertools.count(1000)  # every look at the clock is one second later
    monkeypatch.setattr(after_update.time, "time", lambda: next(clock))

    class Session:
        def __init__(self, id="one"):
            self.id = id
            self.request = None  # the text of the last request

        def send(self, event, **fields):
            """Returns the agent the hook asks for, or None."""
            data = json.dumps({"session_id": self.id, "hook_event_name": event, **fields}, ensure_ascii=False)
            monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data.encode("utf-8")), encoding="cp1252"))
            after_update.main()
            output = capsys.readouterr().out
            if not output:
                return None
            answer = json.loads(output)
            assert answer["decision"] == "block" and event == "Stop"
            self.request = answer["reason"]
            [agent] = [agent for agent, text in after_update.REQUESTS.items()
                       if self.request.startswith(text.partition("{files}")[0])]
            return agent

        def prompt(self):
            assert self.send("UserPromptSubmit", prompt="„Mach weiter“ – ✓") is None

        def stop(self, **fields):
            return self.send("Stop", **fields)

        def start(self, agent):
            assert self.send("SubagentStart", agent_type=agent, agent_id=f"id of {agent}") is None

        def end(self, agent, tests=True):
            if agent == "test-runner" and tests:  # a run of pytest leaves this file behind
                file = after_update.ROOT / ".pytest_cache" / "v" / "cache" / "nodeids"
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text("[]", encoding="utf-8")
                os.utime(file, (after_update.time.time(),) * 2)
            assert self.send("SubagentStop", agent_type=agent, agent_id=f"id of {agent}") is None

        def run(self, agent, meanwhile=lambda: None, **fields):
            self.start(agent)
            meanwhile()
            self.end(agent, **fields)

    return Session


@pytest.fixture
def claude(session):
    """A session in which Claude has just changed the code."""
    claude = session()
    claude.prompt()
    change("x = 1\n")
    return claude


# --- the order -------------------------------------------------------------

def test_check_runs_in_the_right_order(claude):
    assert claude.stop() == "code-reviewer"
    claude.run("code-reviewer")
    change("x = 2\n")  # the fixes
    assert claude.stop() == "test-runner"
    claude.run("test-runner")
    assert claude.stop() == "docs-updater"
    claude.run("docs-updater")
    assert claude.stop() is None
    change("x = 3\n")
    assert claude.stop() == "code-reviewer"


def test_first_request_names_the_files_the_commit_and_all_steps_in_order(claude):
    claude.stop()
    assert "check: app.py." in claude.request and "commit abc123" in claude.request
    positions = [claude.request.index(word) for word in ("code-reviewer", "implement every point", "test-runner", "docs-updater")]
    assert positions == sorted(positions)


def test_request_for_the_documentation_mentions_open_points(claude):
    claude.run("code-reviewer")
    claude.run("test-runner")
    assert claude.stop() == "docs-updater"
    assert "'Must fix' point of the review is still open" in claude.request


def test_steps_before_the_review_do_not_count(claude):
    claude.run("test-runner")
    claude.run("docs-updater")
    assert claude.stop() == "code-reviewer"
    claude.run("code-reviewer")
    assert claude.stop() == "test-runner"


def test_tests_started_during_the_review_do_not_count(claude):
    claude.start("code-reviewer")
    claude.start("test-runner")
    claude.end("code-reviewer")
    claude.end("test-runner")
    assert claude.stop() == "test-runner"


def test_documentation_started_during_the_tests_does_not_count(claude):
    claude.run("code-reviewer")
    claude.start("test-runner")
    claude.start("docs-updater")
    claude.end("test-runner")
    claude.end("docs-updater")
    assert claude.stop() == "docs-updater"


def test_review_of_other_code_does_not_count(claude):
    change("x = 0\n")
    claude.run("code-reviewer")  # before the change
    claude.run("code-reviewer", meanwhile=lambda: change("x = 1\n"))
    assert claude.stop() == "code-reviewer"


def test_change_that_was_taken_back_leaves_no_review_behind(claude):
    claude.run("code-reviewer")
    change("x = 0\n")
    assert claude.stop() is None
    change("x = 2\n")
    assert claude.stop() == "code-reviewer"


def test_tests_count_only_for_the_code_they_ran_on(claude):
    claude.run("code-reviewer")
    claude.run("test-runner")
    change("x = 2\n")
    assert claude.stop() == "test-runner"
    claude.run("test-runner", meanwhile=lambda: change("x = 3\n"))
    assert claude.stop() == "test-runner"


def test_test_runner_may_add_tests_more_than_once(claude):
    claude.run("code-reviewer")
    for i in range(2):
        claude.run("test-runner", meanwhile=lambda: change(f"new = {i}\n", "tests/test_app.py"))
    assert claude.stop() == "docs-updater"


def test_test_runner_that_ran_no_tests_does_not_count(claude):
    claude.run("code-reviewer")
    claude.run("test-runner", tests=False)
    assert claude.stop() == "test-runner"
    claude.run("test-runner")
    change("x = 2\n")
    claude.run("test-runner", tests=False)  # the last run of pytest was before the change
    assert claude.stop() == "test-runner"


def test_agent_whose_start_was_not_seen_does_not_count(claude):
    claude.end("code-reviewer")
    assert claude.stop() == "code-reviewer"


# --- when to ask -----------------------------------------------------------

def test_without_a_change_nothing_happens(session):
    claude = session()
    claude.prompt()
    assert claude.stop() is None


def test_asks_once_per_turn_until_the_step_is_done(claude):
    claude.run("code-reviewer")
    assert claude.stop() == "test-runner"
    assert claude.stop() is None  # Claude has asked the user something instead
    claude.prompt()
    assert claude.stop() == "test-runner"


def test_interrupted_review_is_asked_for_again(claude):
    assert claude.stop() == "code-reviewer"
    claude.prompt()
    assert claude.stop() == "code-reviewer"


def test_never_asks_forever(claude):
    requests = 0
    for i in range(2 * after_update.MAX_REQUESTS):
        claude.prompt()
        change(f"y = {i}\n")
        requests += claude.stop() is not None
    assert requests == after_update.MAX_REQUESTS


def test_session_that_only_answers_is_left_alone(claude, session):
    other = session("two")
    other.prompt()
    assert other.stop() is None
    assert claude.stop() == "code-reviewer"


def test_change_by_someone_else_during_a_turn_is_asked_about_only_once(session):
    claude = session()
    claude.prompt()
    change("x = 1\n")  # the hook cannot see who did this
    assert claude.stop() == "code-reviewer"
    assert "If neither you nor your agents changed any of them, leave them alone" in claude.request
    assert claude.stop() is None  # Claude has left them alone
    claude.prompt()
    assert claude.stop() is None
    change("x = 2\n")
    assert claude.stop() == "code-reviewer"


def test_changes_made_elsewhere_between_two_turns_are_left_alone(session):
    claude = session()
    claude.prompt()
    claude.stop()
    change("x = 1\n")
    claude.prompt()
    assert claude.stop() is None
    change("x = 2\n")  # once Claude changes something too, all of it is checked
    assert claude.stop() == "code-reviewer"


def test_change_in_an_interrupted_turn_is_not_forgotten(claude):
    claude.prompt()
    assert claude.stop() == "code-reviewer"


def test_change_after_the_check_in_the_same_turn_is_not_forgotten(claude):
    for agent in after_update.REQUESTS:
        claude.run(agent)
    change("x = 2\n")
    claude.prompt()  # the turn was interrupted
    assert claude.stop() == "code-reviewer"


def test_finished_check_counts_for_all_sessions(claude, session):
    other = session("two")
    other.prompt()
    change("x = 2\n")
    other.run("code-reviewer")
    for agent in after_update.REQUESTS:
        claude.run(agent)
    assert claude.stop() is None and other.stop() is None
    other.prompt()
    change("x = 3\n")
    assert other.stop() == "code-reviewer"


def test_waits_for_running_agents(claude):
    assert claude.stop(background_tasks=[{"type": "shell"}, {"type": "subagent"}]) is None
    assert claude.stop(background_tasks=[{"type": "shell"}]) == "code-reviewer"


def test_changes_by_agents_in_the_background_count(session):
    claude = session()
    claude.prompt()
    claude.stop(background_tasks=[{"type": "subagent"}])
    change("x = 1\n")
    claude.prompt()  # the report of the agent
    assert claude.stop() == "code-reviewer"


def test_plan_mode_is_left_alone(claude):
    assert claude.stop(permission_mode="plan") is None
    assert claude.stop(permission_mode="default") == "code-reviewer"


def test_line_endings_do_not_count(session):
    claude = session()
    claude.prompt()
    change("x = 0\r\n")
    assert claude.stop() is None


def test_new_and_deleted_files_count(session):
    change("", "old.py")
    claude = session()
    claude.prompt()
    (after_update.ROOT / "old.py").unlink()
    change("", "new.py")
    assert claude.stop() == "code-reviewer" and "check: new.py, old.py." in claude.request


# --- the saved state -------------------------------------------------------

def test_remember_accepts_the_code(claude, monkeypatch):
    monkeypatch.setattr(sys, "argv", [str(HOOK), "--remember"])
    after_update.main()
    monkeypatch.setattr(sys, "argv", [str(HOOK)])
    assert claude.stop() is None
    change("x = 2\n")
    assert claude.stop() == "code-reviewer"


@pytest.mark.parametrize("text", ["", "[]", '{"files": {}}'])
def test_damaged_state_starts_afresh(session, text):
    after_update.STATE.parent.mkdir(parents=True)
    after_update.STATE.write_text(text, encoding="utf-8")
    claude = session()
    claude.prompt()
    assert claude.stop() is None and saved()["files"].keys() == {"app.py"}


def test_session_saved_by_an_older_version_goes_on(claude):
    state = saved()
    state["sessions"]["one"] = {"busy": True}
    after_update.STATE.write_text(json.dumps(state), encoding="utf-8")
    assert claude.stop() == "code-reviewer"


def test_only_the_last_sessions_are_kept(session):
    for i in range(after_update.MAX_SESSIONS + 5):
        session("first").prompt()
        session(f"number {i}").prompt()
    assert list(saved()["sessions"])[-2:] == ["first", f"number {i}"] and len(saved()["sessions"]) == after_update.MAX_SESSIONS


def test_file_in_use_is_tried_again(claude, monkeypatch):
    failures, replace = [1, 2, 3], after_update.os.replace

    def busy(*args):
        if failures:
            failures.pop()
            raise PermissionError("in use")
        replace(*args)
    monkeypatch.setattr(after_update.os, "replace", busy)
    monkeypatch.setattr(after_update.time, "sleep", lambda seconds: None)
    assert claude.stop() == "code-reviewer" and claude.stop() is None
    assert sorted(os.listdir(after_update.STATE.parent)) == ["checked.json", "lock"]


def test_commit_is_unknown_outside_of_a_repository(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    monkeypatch.delenv("GIT_DIR", raising=False)
    assert real_head() == "HEAD"


# --- with real programs ----------------------------------------------------

def registered_hooks():
    hooks = json.loads((PROJECT / ".claude" / "settings.json").read_text(encoding="utf-8")).get("hooks", {})
    return {event: [group for group in groups if HOOK.name in json.dumps(group)] for event, groups in hooks.items()}


@pytest.fixture
def start_hook(tmp_path):
    """Starts the hook in the test project with the command from the settings."""
    groups = registered_hooks().get("SubagentStart")
    if not groups:
        pytest.skip("the check after every update was switched off")
    args = [arg.replace("${CLAUDE_PROJECT_DIR}", str(tmp_path)) for arg in groups[0]["hooks"][0]["args"]]
    return lambda: subprocess.Popen([sys.executable, *args], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)


def test_settings_call_the_hook_for_the_three_agents(start_hook):
    for event in ("UserPromptSubmit", "SubagentStart", "SubagentStop", "Stop"):
        [group] = registered_hooks()[event]
        assert group.get("matcher", "") == ("|".join(after_update.REQUESTS) if event.startswith("Subagent") else "")
    for agent in after_update.REQUESTS:
        assert f"\nname: {agent}\n" in (PROJECT / ".claude" / "agents" / f"{agent}.md").read_text(encoding="utf-8")


def test_events_at_the_same_moment_are_all_noted(start_hook, tmp_path):
    (tmp_path / ".claude" / "hooks").mkdir(parents=True)
    shutil.copy(HOOK, tmp_path / ".claude" / "hooks")
    processes = [start_hook() for _ in range(8)]  # each one waits for its event
    for i, process in enumerate(processes):
        event = {"session_id": "one", "hook_event_name": "SubagentStart", "agent_type": "code-reviewer", "agent_id": f"{i}"}
        process.stdin.write(json.dumps(event).encode())
        process.stdin.flush()
    for process in processes:
        process.stdin.close()
    assert [process.wait(30) for process in processes] == [0] * 8
    assert sorted(saved()["sessions"]["one"]["running"]) == [f"{i}" for i in range(8)]


def test_missing_hook_does_not_block_claude(start_hook):
    process = start_hook()
    process.communicate(b"{}", timeout=30)
    assert process.returncode == 1  # Claude Code throws a prompt away if a hook ends with 2


def test_a_real_run_of_pytest_is_noticed(tmp_path):
    change("def test_a():\n    assert False\n", "tests/test_a.py")
    change("[pytest]\n", "pytest.ini")
    before = now()
    assert not after_update.tests_ran(before)
    subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=tmp_path, stdout=subprocess.DEVNULL, timeout=60)
    assert after_update.tests_ran(before) and not after_update.tests_ran(now() + 1)
