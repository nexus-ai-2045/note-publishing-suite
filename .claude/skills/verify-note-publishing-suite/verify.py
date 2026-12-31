#!/usr/bin/env python3
"""利用者と同じコマンドを仮の下書きで動かし、止まる物が止まり、通る物が通るかを確かめる。

Noteへは接続しない。値はすべて仮の物。使い方: python verify.py [--keep 証拠のフォルダ]
終了コード: 0 すべて期待どおり / 1 期待と違う / 2 確かめられない項目がある
"""

from __future__ import annotations

import argparse
import json
import os
import re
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
        shown = f"$ {' '.join(command)}\n終了値 {done.returncode}\n{done.stdout}{done.stderr}\n"
        for place, name in ((self.base, "<仮>"), (ROOT, "<リポジトリ>"), (Path.home(), "<ホーム>")):
            shown = shown.replace(str(place), name)
        self.log.append(shown)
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


def approval_gate(lab: Lab) -> bool:
    """承認以外は全部そろえる。空の記録で止めると、承認の照合が壊れても気づけない。"""
    article, talk = "sample", "sample-conversation"
    source, draft = lab.write("source.md", "元の文"), lab.write("article.md", "今の本文")
    research, entries = lab.write("research.md", "調べた結果"), lab.write("entries.json", "[]")
    lab.write("voice.md", "文体の見本")
    settings = lab.write("settings.json", json.dumps({
        "schema_version": "nps-workspace-settings/v1", "workspace_root": ".",
        "storage": {"drafts": ".", "sources": ".", "feedback": "feedback"},
        "style": {"default_profile": "voice.md", "article_profiles": {}}}))
    record = ("--settings", settings, "--article-id", article, "--source", source, "--draft", draft)
    saved = json.loads(lab.script("note_feedback.py", *record, "--prior-draft", source, "--entries", entries,
                                  "--conversation-id", talk).stdout)
    read = json.loads(lab.script("note_feedback.py", *record, "--readback").stdout)
    packet = {"schema_version": "note-workflow-review/v1", "article_id": article, "conversation_id": talk,
              "route": "direct_draft", "receipts": [], "source_snapshot": str(source), "draft": str(draft),
              "research_report": str(research), "ssot_readback": read["settings_readback"],
              "feedback_readback": saved["feedback_readback"]}

    def check(stage: str) -> tuple[int, dict]:
        path = lab.write("packet.json", json.dumps(packet, ensure_ascii=False))
        done = lab.script("note_workflow_gate.py", "--packet", path, "--stage", stage,
                          "--conversation-id", talk, "--settings", settings)
        return done.returncode, json.loads(done.stdout)

    code, waiting = check("research")
    if code == 0 or waiting["status"] != "blocked" or waiting["reasons"] != waiting["approval_reasons"]:
        return False  # 止まる理由は、承認が無いことだけのはず
    packet["receipts"] = [{"article_id": article, "conversation_id": talk, "stage": "research",
                           "subject_sha256": waiting["subject_hashes"]["research"], "actor": "user",
                           "status": "approved", "evidence_ref": "sample://approval",
                           "observed_at": "2027-01-01T00:00:00+09:00"}]
    code, approved = check("research")
    if code != 0 or approved["status"] != "approved":
        return False
    code, publish = check("publish")
    if code == 0 or publish["status"] != "blocked" or publish["automation_allowed"] is not False:
        return False
    lab.write("research.md", "承認の後に変えた結果")
    code, stale = check("research")
    return code != 0 and stale["status"] == "blocked" and stale["reasons"] == stale["approval_reasons"]


def editor_readback(lab: Lab) -> bool:
    good = lab.script("note_editor_prepublish_verify.py", OBSERVED, "--json")
    observed = json.loads(OBSERVED.read_text(encoding="utf-8"))
    observed["footer"]["nodes"] = []
    broken = lab.write("no-footer.json", json.dumps(observed, ensure_ascii=False))
    stopped = lab.script("note_editor_prepublish_verify.py", broken, "--json")
    return good.returncode == 0 and stopped.returncode != 0 and json.loads(stopped.stdout)["ok"] is False


def package_passed(done: subprocess.CompletedProcess) -> bool:
    """終了値だけでは、何も調べずに終わった検査を見逃す。"""
    count = re.search(r"(?m)^checked_count=(\d+)\s*$", done.stdout)
    return (done.returncode == 0 and "OK public package verification passed" in done.stdout
            and count is not None and int(count[1]) > 0)


def package(lab: Lab) -> bool:
    if not shutil.which("sh"):
        raise Unverified("sh がありません")
    return package_passed(lab.run("sh", ROOT / "scripts/verify_public_package.sh"))


def package_windows(lab: Lab) -> bool:
    if not shutil.which("pwsh"):
        raise Unverified("PowerShell（pwsh）がありません")
    return package_passed(lab.run("pwsh", "-NoProfile", "-File", ROOT / "scripts/verify_public_package.ps1"))


CHECKS = {
    "下書きの検査: 見本は通り、鍵の入った下書きは止まる": draft_check,
    "プレビュー: 題名と本文が画面のファイルに出る": preview,
    "承認の門: 承認が無ければ止まり、あれば通り、中身を変えるとまた止まる": approval_gate,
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
