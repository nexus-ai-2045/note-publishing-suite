#!/usr/bin/env python3
"""利用者と同じコマンドを仮の下書きで動かし、止まる物が止まり、通る物が通るかを確かめる。

Noteへは接続しない。値はすべて仮の物。使い方: python verify.py [--keep 証拠のフォルダ]
終了コード: 0 すべて期待どおり / 1 期待と違う / 2 確かめられない項目がある
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SAMPLE = ROOT / "content/drafts/sample-note-prepublish-fixture.md"
OBSERVED = ROOT / "data/note_editor_prepublish_observation.fixture.json"
# 仮の鍵。ここに形のまま書くと、このリポジトリ自身の検査が止める。
KEY = "gh" + "p_" + "a" * 36


class Unverified(Exception):
    """この環境では確かめられない。合格にも不合格にも数えない。"""


class Lab:
    def __init__(self, base: Path) -> None:
        self.base, self.log = base, []

    def run(self, *args: object) -> subprocess.CompletedProcess:
        command = [str(a) for a in args]
        done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                              timeout=300, env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"})
        shown = " ".join(command).replace(str(ROOT), ".").replace(str(self.base), "<仮>")
        self.log.append(f"$ {shown}\n終了値 {done.returncode}\n{done.stdout}{done.stderr}\n")
        return done

    def script(self, name: str, *args: object) -> subprocess.CompletedProcess:
        return self.run(sys.executable, ROOT / "scripts" / name, *args)

    def write(self, name: str, text: str) -> Path:
        path = self.base / name
        path.write_text(text, encoding="utf-8")
        return path


def draft_check(lab: Lab) -> bool:
    good = lab.script("pre_publish_check.py", SAMPLE, "--json")
    bad = lab.write("key.md", SAMPLE.read_text(encoding="utf-8") + f"\n{KEY}\n")
    stopped = lab.script("pre_publish_check.py", bad, "--json")
    codes = {issue["code"] for issue in json.loads(stopped.stdout)["issues"] if issue["severity"] == "error"}
    return (good.returncode == 0 and json.loads(good.stdout)["overall"] in ("ok", "warning")
            and stopped.returncode != 0 and codes == {"secret_like_value"})


def preview(lab: Lab) -> bool:
    draft = lab.write("draft.md", "# 題名の確認\n\n本文の確認。\n")
    page = lab.base / "draft.html"
    done = lab.script("note_preview.py", draft, "-o", page)
    text = page.read_text(encoding="utf-8") if page.is_file() else ""
    return done.returncode == 0 and "題名の確認" in text and "本文の確認。" in text


def publish_gate(lab: Lab) -> bool:
    packet, settings = lab.write("packet.json", "{}"), lab.write("settings.json", "{}")
    done = lab.script("note_workflow_gate.py", "--packet", packet, "--stage", "publish",
                      "--conversation-id", "sample", "--settings", settings)
    result = json.loads(done.stdout)
    return done.returncode != 0 and result["status"] == "blocked" and result["automation_allowed"] is False


def editor_readback(lab: Lab) -> bool:
    good = lab.script("note_editor_prepublish_verify.py", OBSERVED, "--json")
    observed = json.loads(OBSERVED.read_text(encoding="utf-8"))
    observed["footer"]["nodes"] = []
    broken = lab.write("no-footer.json", json.dumps(observed, ensure_ascii=False))
    stopped = lab.script("note_editor_prepublish_verify.py", broken, "--json")
    return good.returncode == 0 and stopped.returncode != 0 and json.loads(stopped.stdout)["ok"] is False


def package(lab: Lab) -> bool:
    if not shutil.which("sh"):
        raise Unverified("sh がありません")
    return lab.run("sh", ROOT / "scripts/verify_public_package.sh").returncode == 0


def package_windows(lab: Lab) -> bool:
    if not shutil.which("pwsh"):
        raise Unverified("PowerShell（pwsh）がありません")
    return lab.run("pwsh", "-NoProfile", "-File", ROOT / "scripts/verify_public_package.ps1").returncode == 0


CHECKS = {
    "下書きの検査: 見本は通り、鍵の入った下書きは止まる": draft_check,
    "プレビュー: 題名と本文が画面のファイルに出る": preview,
    "公開直前の門: 承認の記録が無ければ止まる": publish_gate,
    "編集画面の照合: 見本は通り、末尾カードが消えた画面は止まる": editor_readback,
    "配布物の検査（sh）": package,
    "配布物の検査（PowerShell）": package_windows,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--keep", type=Path, help="動かした命令と出力を残すフォルダ")
    args = parser.parse_args()
    failed = unverified = False
    with tempfile.TemporaryDirectory() as scratch:
        lab = Lab(Path(scratch).resolve())
        for name, check in CHECKS.items():
            try:
                passed = check(lab)
                print(f"{'OK' if passed else 'NG'} {name}")
                failed |= not passed
            except Unverified as reason:
                print(f"未確認 {name}: {reason}")
                unverified = True
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
                print(f"NG {name}: 結果を読めません（{type(exc).__name__}）")
                failed = True
    if args.keep:
        args.keep.mkdir(parents=True, exist_ok=True)
        (args.keep / "commands.log").write_text("\n".join(lab.log), encoding="utf-8")
    return 1 if failed else 2 if unverified else 0


if __name__ == "__main__":
    raise SystemExit(main())
