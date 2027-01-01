---
name: verify-nps
description: NPS の下書き・編集・承認・配布・共同保存を手元で検査する。制作手順や検査の修正後、記事を送信せずに確かめるときに使う。
---

# NPSの動作を確かめる

リポジトリの直下で実行する。見本と一時ファイルを使う。実際の記事、アカウント、外部の保存先は使わない。Python の検査環境を有効にして `python` と `python3` の両方が使えることを確認する。

## どれを実行するか

| 変更した対象 | 操作と合格条件 |
| --- | --- |
| 原稿・プレビュー・公開前の画面 | 下の共通検査で見本の原稿と表示を確認する。秘密情報を含む見本と末尾カード欠落は止まる。 |
| 本人の承認 | 共通検査で承認前に止まり、承認後に通り、対象を変えると再び止まる。構造変更もある時は `python -m pytest -q tests/test_note_workflow_gate.py` で配置の順を確認する。 |
| 配布・インストール | 共通検査のシェルと PowerShell の両方を確認する。 |
| 共同執筆の保存 | `python -m pytest -q tests/test_note_collaborative_session.py tests/test_note_draft_durability.py` と下の保存モデルの検査で、競合・停止・復旧を確認する。 |

## 共通検査

```sh
python .claude/skills/verify-note-publishing-suite/verify.py --keep "$(mktemp -d)"
```

[既存の検査手順](../../../.claude/skills/verify-note-publishing-suite/SKILL.md)と同じ実行ファイルを使う。出力した判定と、指定先の `commands.log` を照合する。終了値は0が合格、1が失敗、2が未確認。失敗か未確認の項目は原因と再開条件を返す。変更した入口は通常入力と異常入力の両方で試す。

## 保存モデルの検査

Java と検証済みの `tla2tools.jar` を用意し、手元のファイルの絶対パスを渡す。

```sh
bash .claude/skills/verify-collaborative-save/run.sh "${TLA2TOOLS:?検証済みjarの絶対パスを指定}"
```

[保存の検証範囲](../../../.claude/skills/verify-collaborative-save/SKILL.md)を確認する。現行モデルは違反ゼロ、条件を崩した5例はそれぞれ想定した違反が出る。実装との対応が古い場合は未確認とする。

変更した機能、試した操作、通った条件、止まった条件、証拠の場所、未確認の実機を報告する。公開前は既存の配布検査と全件検査も通す。実際のnoteへの保存・公開はこの手順の範囲外。
