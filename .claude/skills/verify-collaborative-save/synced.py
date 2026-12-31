"""モデルが表す関数が、最後に照らした時から変わっていないか。--write で、照らし直した事を記録する。"""
import ast
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[2] / "scripts" / "note_collaborative_session.py"
FUNCTIONS = {"_atomic", "_preserve_draft", "_locked", "_settled", "_read", "_public", "get_theme", "list_themes",
             "create_theme", "mutate", "_article_action", "_history", "_commit", "_recovery_plan", "_recover"}


def current() -> dict[str, str]:
    source = SOURCE.read_text(encoding="utf-8")
    return {node.name: hashlib.sha256(ast.get_source_segment(source, node).encode()).hexdigest()
            for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.FunctionDef) and node.name in FUNCTIONS}


if __name__ == "__main__":
    record, now = HERE / "synced.json", current()
    if sys.argv[1:] == ["--write"]:
        record.write_text(json.dumps(now, indent=2) + "\n", encoding="utf-8")
    old = json.loads(record.read_text(encoding="utf-8"))
    changed = sorted(name for name in FUNCTIONS if name not in now or old.get(name) != now[name])
    if changed:
        sys.exit(f"モデルと照らした後に変わっています: {', '.join(changed)}。SKILL.md の「変更が当てはまるか」の順で見直します")
