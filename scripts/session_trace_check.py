#!/usr/bin/env python3
"""PRに入るコミット文とPR本文に、AIの会話を指す行やURLがあれば止める。"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
# 道具の案内（https://claude.ai/code だけ）は会話を指さないので通す。
SESSION_TRACE = re.compile(
    r"^\s*(?:Claude|Codex)-Session\s*:"
    r"|claude\.ai/(?:code/(?:sessions?|project)|chat|share|project)[_/]"
    r"|(?:chatgpt\.com|chat\.openai\.com)/(?:g/[^/\s]+/)?(?:c|share|s|codex/(?:cloud/)?tasks)/"
    r"|codex://threads/",
    re.IGNORECASE | re.MULTILINE,
)


def traced_lines(text: str) -> list[int]:
    """当たった行の番号を返す。値は出力に写さない。"""
    return sorted({text.count("\n", 0, m.end()) + 1 for m in SESSION_TRACE.finditer(text)})


def commit_messages(root: Path, base_ref: str) -> list[tuple[str, str]]:
    if not base_ref.strip():
        raise RuntimeError("比較元が空です")
    result = subprocess.run(
        ["git", "log", "-z", "--format=%h%n%B", f"{base_ref}..HEAD", "--"],
        cwd=root, capture_output=True, check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode("utf-8", "replace").strip())
    entries = result.stdout.decode("utf-8", "replace").split("\0")
    return [tuple(entry.split("\n", 1)) for entry in entries if entry]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-ref", default="origin/main")
    parser.add_argument("--review-file", type=Path, help="PRの題名と本文を書いたファイル")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    try:
        sources = [(f"コミット {sha}", body) for sha, body in commit_messages(args.root, args.base_ref)]
        if args.review_file:
            sources.append(("PRの題名・本文", args.review_file.read_text(encoding="utf-8")))
    except (OSError, UnicodeDecodeError, RuntimeError) as exc:
        print(f"未確認: 読めませんでした（{exc}）", file=sys.stderr)
        return 2
    found = [(name, lines) for name, body in sources if (lines := traced_lines(body))]
    for name, lines in found:
        print(f"NG {name}: {', '.join(map(str, lines))}行目に、AIの会話を指す行かURLがあります")
    if found:
        print("公開すると消せません。PR本文は書き直します。コミットは、その行を除いて新しい枝に作り直し、PRを出し直します。")
        return 1
    print(f"OK AIの会話を指す行なし（{len(sources)}件）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
