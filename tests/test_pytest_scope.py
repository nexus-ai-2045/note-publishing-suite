"""通常検査が別worktreeのテストを混ぜないことを実際のpytest収集で確認する。"""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def _git(root, *args):
    env = os.environ.copy()
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        env.pop(key, None)
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    return subprocess.check_output(
        ["git", "-c", "core.hooksPath=/dev/null", *args], cwd=root,
        env=env, text=True, stderr=subprocess.DEVNULL,
    ).strip()


def _repo(root):
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "commit", "--allow-empty", "-qm", "fixture")
    return _git(root, "rev-parse", "HEAD")


def test_default_collection_excludes_foreign_worktree(tmp_path):
    root = Path(__file__).resolve().parents[1]
    (tmp_path / "pytest.ini").write_bytes((root / "pytest.ini").read_bytes())
    for directory in ("tests", "scripts", ".worktrees/foreign/tests"):
        (tmp_path / directory).mkdir(parents=True)
    (tmp_path / "tests/test_owned.py").write_text("def test_owned(): pass\n")
    (tmp_path / "scripts/test_skill_integration.py").write_text("def test_integration(): pass\n")
    (tmp_path / ".worktrees/foreign/tests/test_foreign.py").write_text(
        "raise AssertionError('foreign worktree must not be imported')\n")
    result = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"],
                            cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "test_owned.py::test_owned" in result.stdout
    assert "test_skill_integration.py::test_integration" in result.stdout
    assert "foreign" not in result.stdout


def test_only_root_managed_worktree_output_is_ignored(tmp_path):
    target = tmp_path / "repo"
    _repo(target)
    (target / ".gitignore").write_text((ROOT / ".gitignore").read_text(encoding="utf-8"), encoding="utf-8")
    managed = target / ".worktrees/fixture/source.md"
    managed.parent.mkdir(parents=True)
    managed.write_text("managed checkout output", encoding="utf-8")
    source = target / "content/sources/author.md"
    source.parent.mkdir(parents=True)
    source.write_text("source remains tracked", encoding="utf-8")
    nested = target / "content/.worktrees/source.md"
    nested.parent.mkdir(parents=True)
    nested.write_text("unrelated source path", encoding="utf-8")
    assert _git(target, "check-ignore", str(managed)) == str(managed)
    for file in (source, nested):
        result = subprocess.run(["git", "check-ignore", str(file)], cwd=target, capture_output=True)
        assert result.returncode == 1
        _git(target, "add", str(file))
        assert _git(target, "ls-files", "--error-unmatch", str(file))
