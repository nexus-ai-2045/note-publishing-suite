---
name: verify-note-publishing-suite
description: note-publishing-suite の変更が、利用者の使い方で本当に効くかを確かめる。`scripts/`・`skills/`・`package.yaml`・配布物を変えた後、PR を出す前に使う。文書の文言だけの変更には使わない。
---

# note-publishing-suite を利用者の使い方で確かめる

1. 変えた所の試験を動かす。`git grep -l <変えたファイルの名前から拡張子を除いた物> -- tests scripts/test_skill_integration.py` で引き、出た物を全部動かす。

   ```bash
   python -m pytest <試験のファイル> -q
   ```

2. 利用者と同じコマンドを、仮の下書きで動かす。

   ```bash
   python .claude/skills/verify-note-publishing-suite/verify.py --keep "$(mktemp -d)"
   ```

   0 はすべて期待どおり、1 は期待と違う、2 は確かめられない項目がある。2 を合格と書かない。証拠のフォルダに、動かした命令と出力が残る。

3. 変えた入口が上の表示に無ければ、その入口を利用者と同じ引数で1回動かす。空の値、欠けた値、形の違う値のうち当てはまる物を渡し、間違った結果を黙って出さないことを見る。

4. コミットした後、PR の前に、全体を1回だけ動かす。版の検査はコミット済みの差分を見る。落ちたら `scripts/bump_package_version.py` で版を上げる。

   ```bash
   python -m ruff check scripts tests .claude
   python -m pytest scripts/test_skill_integration.py tests -q
   python scripts/docs_sync_check.py --base-ref origin/main
   VERSION_BUMP_BASE_REF=origin/main python scripts/check_version_bump.py
   ```

5. 動かした物、結果、未確認の物を報告する。失敗したら原因を直して1からやり直す。検査や見本を弱めて通さない。

Note への保存・投稿・予約・共有と、GitHub 上の自動検査は対象外。承認の門は調査の段階で動かす。公開の段階で承認がそろった時に開くことは `tests/test_note_workflow_gate.py` が見る。実際の編集画面との一致は「未確認」と書く。

## 変えるとき

検査の入口や結果の形を変えたら、`verify.py` に項目を足す。足した項目は、直す前の版で1回 NG になることを確かめる。
