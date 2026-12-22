"""Keeps the check after every update in its order: review, fixes, tests, documentation.

Claude Code calls this script (see .claude/settings.json) on four events:

  UserPromptSubmit  A turn begins. The state of the code is noted, because a session is only
                    asked about changes made while it was working.
  SubagentStart     One of the three agents begins. If it is its turn, the time and the code
                    are noted.
  SubagentStop      It has finished. Its step is done if it was its turn, if nobody changed the
                    code meanwhile and, for test-runner, if pytest really ran. After the last
                    step the current code is remembered as checked.
  Stop              Claude wants to end its turn. If Python files changed while it was working
                    and are not checked yet, it is told which step comes next.

The script never runs the tests itself: they have to wait for the fixes from the review.

"--remember" accepts the current code as checked. To switch the check off, remove the
hooks from .claude/settings.json.
"""
import contextlib
import hashlib
import json
import msvcrt
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / ".claude" / "state" / "checked.json"
WATCHED = ("*.py", "tests/*.py", ".claude/hooks/*.py")
WORKERS = {"subagent", "teammate", "workflow"}  # background tasks that can still change files
MAX_REQUESTS = 6  # per session and check: a check costs tokens, so a fault here must not repeat it forever
MAX_SESSIONS = 20  # the ones used last are kept

REQUESTS = {
    "code-reviewer": (
        "Python files changed since the last finished check: {files}. If neither you nor your agents changed any of "
        "them, leave them alone and end your turn. Otherwise do the check from CLAUDE.md now, one step after the "
        "other: (1) run code-reviewer on these files, tell it that the changes began at commit {commit}, and wait "
        "for its report; (2) implement every point it lists under 'Must fix'; (3) only then run test-runner and "
        "tell it what was done about each point; (4) run docs-updater with the results of all steps. Run no tests "
        "before step 3. Then answer the user, including the result of the check."
    ),
    "test-runner": (
        "The check after the update is not finished: no tests have run on the current code. Make sure that every "
        "'Must fix' point of the review is implemented, then run test-runner, then docs-updater. If a point still "
        "waits for a decision from the user, ask them and run no tests. If more than the fixes changed since the "
        "review, start again with code-reviewer."
    ),
    "docs-updater": (
        "The check after the update is not finished. If a 'Must fix' point of the review is still open, or a test "
        "failed because of the change, fix that and run test-runner again, or ask the user if it needs their "
        "decision. Otherwise run docs-updater with the results of the review, the fixes and the tests."
    ),
}


# --- the code --------------------------------------------------------------

def fingerprint():
    """File name -> hash. Line endings do not count, because git may change them."""
    files = sorted({f for pattern in WATCHED for f in ROOT.glob(pattern)})
    return {f.relative_to(ROOT).as_posix(): hashlib.sha256(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for f in files}


def digest(files):
    """One short value that stands for all of these files."""
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:16]


def head():
    """The last commit, or "HEAD" if git cannot tell."""
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              check=True, timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "HEAD"


def tests_ran(since):
    """Whether a pytest run in this project has ended after this moment. pytest writes the file at every end."""
    try:
        return os.path.getmtime(ROOT / ".pytest_cache" / "v" / "cache" / "nodeids") > since
    except FileNotFoundError:
        return False


# --- the saved state -------------------------------------------------------

def patiently(action):
    """Try again for a few seconds while another event or program uses the file."""
    for _ in range(100):
        try:
            return action()
        except PermissionError:
            time.sleep(0.05)
    return action()


@contextlib.contextmanager
def alone():
    """Events can arrive at the same moment, for example when two agents start. They wait for each other here."""
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with open(STATE.with_name("lock"), "a") as file:
        patiently(lambda: msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1))
        try:
            yield
        finally:
            msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)


def load(files):
    """The saved state. In a new clone or worktree there is none: its code counts as checked."""
    try:
        state = json.loads(patiently(lambda: STATE.read_text(encoding="utf-8")))
        return {key: state[key] for key in ("files", "commit", "sessions")}
    except (FileNotFoundError, ValueError, KeyError, TypeError):
        return {"files": files, "commit": head(), "sessions": {}}


def save(state):
    temporary = STATE.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=1), encoding="utf-8")
    patiently(lambda: os.replace(temporary, STATE))


def new_check():
    """What is noted about a check in a session."""
    return {
        "changed": False,  # code changed while this session was busy, and is not checked yet
        "done": {},        # finished steps: {agent: the code it worked on}
        "asked": None,     # the last request of this turn
        "requests": 0,     # how many there were
    }


def accept(state, files):
    """From now on this code counts as checked, in all sessions."""
    state.update(files=files, commit=head())
    for session in state["sessions"].values():
        session.update(new_check(), seen=digest(files))


# --- the order -------------------------------------------------------------

def next_step(done, code):
    """The agent whose turn it is."""
    if "code-reviewer" not in done:
        return "code-reviewer"
    return "docs-updater" if done.get("test-runner") == code else "test-runner"


def is_turn(agent, done, code):
    """Reviews and tests may also be repeated, but no tests before the first review."""
    if agent == "test-runner":
        return "code-reviewer" in done
    return agent == "code-reviewer" or agent == next_step(done, code)


# --- the events ------------------------------------------------------------

def handle(event, state, files):
    """Note an event in the state. Returns the request to Claude, or None."""
    kind, agent, agent_id = event.get("hook_event_name"), event.get("agent_type"), event.get("agent_id")
    changed = sorted(name for name in files.keys() | state["files"].keys() if files.get(name) != state["files"].get(name))
    code = digest(files)
    # What nobody may change while this agent works. test-runner itself adds tests.
    basis = digest({name: value for name, value in files.items() if agent != "test-runner" or not name.startswith("tests/")})

    session_id = event.get("session_id", "")
    session = {
        "seen": None,   # the code at the last event of this session
        "busy": False,  # a turn is running, or agents it started
        "running": {},  # agents that began when it was their turn: {ID: {"time": ..., "basis": ...}}
        **new_check(),
        **state["sessions"].pop(session_id, {}),
    }
    state["sessions"] = {**dict(list(state["sessions"].items())[1 - MAX_SESSIONS:]), session_id: session}
    request = None

    if kind == "UserPromptSubmit":
        if session["busy"] and session["seen"] != code:  # the turn before was interrupted, or its agents went on
            session["changed"] = True
        session.update(seen=code, busy=True, asked=None)

    elif kind == "SubagentStart":
        if is_turn(agent, session["done"], code):
            session["running"][agent_id] = {"time": time.time(), "basis": basis}

    elif kind == "SubagentStop":
        start = session["running"].pop(agent_id, None)
        if (changed and start and start["basis"] == basis and is_turn(agent, session["done"], code)
                and (agent != "test-runner" or tests_ran(start["time"]))):
            session["done"][agent] = code
            if agent == "docs-updater":
                accept(state, files)

    elif kind == "Stop":
        if session["seen"] != code:
            session["changed"] = True
        working = any(task.get("type") in WORKERS for task in event.get("background_tasks") or [])
        step = next_step(session["done"], code)
        if changed and session["changed"] and not working and event.get("permission_mode") != "plan":
            if session["asked"] != [step, code]:
                if session["requests"] < MAX_REQUESTS:
                    session.update(asked=[step, code], requests=session["requests"] + 1)
                    request = REQUESTS[step].format(files=", ".join(changed), commit=state["commit"])
            elif step == "code-reviewer":  # Claude was asked and left the files alone, so they are not its own
                session.update(new_check())
        session.update(seen=code, busy=working or request is not None)

    if not changed:
        session.update(new_check())
    return request


def main():
    remember = "--remember" in sys.argv
    event = None if remember else json.loads(sys.stdin.buffer.read())  # bytes: the console encoding breaks umlauts
    request = None
    with alone():
        files = patiently(fingerprint)
        state = load(files)
        if remember:
            accept(state, files)
        else:
            request = handle(event, state, files)
        save(state)
    if request:
        print(json.dumps({"decision": "block", "reason": request}))


if __name__ == "__main__":
    main()
