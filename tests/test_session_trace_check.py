import importlib.util
import json
from pathlib import Path
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("session_trace_check", ROOT / "scripts/session_trace_check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

CLAUDE = "https://claude.ai/" + "code/session_" + "0" * 24
TRACES = [
    "Claude-" + "Session: " + CLAUDE,
    "claude-" + "session : x",
    "見る: " + CLAUDE,
    "https://claude.ai/" + "code/project/chan_0?thread=cmsg_0",
    "https://claude.ai/" + "share/0",
    "https://chatgpt.com/" + "c/0",
    "https://chatgpt.com/" + "codex/tasks/task_0",
    "codex://" + "threads/0",
]
CLEAN = [
    "🤖 Generated with [Claude Code](https://claude.ai/code)",
    "Claude-Session の行を止める検査を足す",
    "https://code.claude.com/docs/en/share-sessions",
    "https://chatgpt.com/codex",
]


@pytest.fixture
def repo(tmp_path):
    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                        *args], cwd=tmp_path, check=True, capture_output=True)

    def commit(message):
        git("commit", "-q", "--allow-empty", "-m", message)

    git("init", "-q", "-b", "main")
    commit("前からある行\n\n" + TRACES[0])
    git("checkout", "-q", "-b", "work")
    return tmp_path, commit


def run(path, *args):
    return check.main(["--root", str(path), "--base-ref", "main", *args])


@pytest.mark.parametrize("trace", TRACES)
def test_stops_commit_message_without_printing_the_value(repo, capsys, trace):
    path, commit = repo
    commit("直し\n\n" + trace)
    commit("次の直し")
    assert run(path) == 1
    output = capsys.readouterr().out
    assert "3行目" in output
    assert "0" * 24 not in output


@pytest.mark.parametrize("line", CLEAN)
def test_passes_ordinary_message_and_ignores_history_already_in_base(repo, line):
    path, commit = repo
    commit("直し\n\n" + line)
    assert run(path) == 0


def test_stops_pull_request_body(repo, tmp_path_factory):
    path, commit = repo
    commit("直し")
    body = tmp_path_factory.mktemp("pr") / "body.txt"
    body.write_text("題名\n本文\n" + CLAUDE, encoding="utf-8")
    assert run(path, "--review-file", str(body)) == 1


def test_unreadable_input_is_not_a_pass(repo):
    path, _ = repo
    assert check.main(["--root", str(path), "--base-ref", "missing"]) == 2
    assert run(path, "--review-file", str(path / "missing")) == 2


def test_pull_request_gate_and_claude_settings_are_connected():
    workflow = (ROOT / ".github/workflows/test.yml").read_text(encoding="utf-8")
    job = workflow.split("\n  docs-sync:\n", 1)[1].split("\n  all-green:\n", 1)[0]
    assert "python scripts/session_trace_check.py" in job
    settings = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8"))
    assert settings["attribution"] == {"commit": "", "pr": "", "sessionUrl": False}
