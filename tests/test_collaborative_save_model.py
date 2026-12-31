"""共同執筆の保存のモデルが今のコードを表しているか。モデルの検査は、java と TLA2TOOLS がある時だけ流す。"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / ".claude/skills/verify-collaborative-save"
SESSION = "scripts/note_collaborative_session.py"


def synced(folder: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-X", "utf8", "-B", str(folder / "synced.py")],
                          capture_output=True, text=True, encoding="utf-8", check=False)


def test_model_was_reviewed_after_the_last_change_to_saving() -> None:
    result = synced(MODEL)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("old, new", [("fcntl.LOCK_EX if write else fcntl.LOCK_SH", "fcntl.LOCK_EX"),
                                      ("def _recover(", "def _gone(")])
def test_changed_or_removed_function_asks_for_a_review(tmp_path: Path, old: str, new: str) -> None:
    folder = tmp_path / ".claude/skills/verify-collaborative-save"
    shutil.copytree(MODEL, folder)
    text = (ROOT / SESSION).read_text(encoding="utf-8")
    assert old in text
    (tmp_path / "scripts").mkdir()
    (tmp_path / SESSION).write_text(text.replace(old, new), encoding="utf-8")
    result = synced(folder)
    assert result.returncode == 1 and "変わっています" in result.stderr


@pytest.mark.skipif(not os.environ.get("TLA2TOOLS") or not shutil.which("java"), reason="java と TLA2TOOLS が無い。run.sh で流す")
def test_model_breaks_only_where_expected() -> None:
    result = subprocess.run(["bash", str(MODEL / "run.sh")], capture_output=True, text=True, encoding="utf-8", check=False)
    assert result.returncode == 0 and result.stdout.count("予想どおり") == 6, result.stdout
