# セキュリティ方針

Note Publishing Suite は、ローカルファーストのワークフローパッケージです。

追跡ファイルには認証情報、Cookie、トークン、非公開 URL、個人識別子、
未公開記事素材を含めない方針です。

## 対象範囲

現時点のセキュリティレビュー対象は次です。

- `scripts/` 配下のローカルスクリプト
- `SKILL.md` と `skills/` 配下のスキル指示
- `adapters/` 配下のアダプター指示
- `data/` 配下のローカル台帳スキーマ
- `writing-app/` 配下の共同執筆の画面
- `.github/workflows/` 配下のread-only docs-sync検査

このパッケージはホスト型サービスを運用しません。

docs-sync workflowは`contents: read`のみを要求し、repositoryへのcommit、push、
PR編集、comment投稿を行いません。失敗時のartifactには検査JSONと生成物patchだけを含めます。

## 守る物と、起こりうる事

このパッケージは、利用者が自分の端末で、自分の記事のために動かします。

| 守る物 | 起こりうる事 | 止める所 |
|---|---|---|
| 公開の判断 | 承認の無い記事や、承認の後に変わった原稿が公開へ進む | [公開ゲート](skills/note-publication-gate/SKILL.md)。AIは本人の承認を代行しない |
| 原稿と本人の手直し | 同時の保存や古い稿で上書きする | 版の照合と旧ファイルの保全（[保存・採否と復旧](docs/collaborative-writing.md#保存採否と復旧)） |
| 許可していない素材 | 関係の無いファイルを読み、AIへ送る | 外部設定の読み取り範囲。生成には、選んだテーマの対話と素材だけを渡す（[AIとの接続](docs/collaborative-writing.md#aiとの接続)） |
| AIの呼び出し | 素材に混ざった指示で、文章を作る以外の操作が動く | 一時フォルダーから読み取り専用で呼び、文章生成以外の実行を見つけたら候補を捨てる（`scripts/note_collaborative_ai.py`） |
| 認証情報と個人の情報 | 追跡ファイル、ログ、公開 package に写る | 下の「公開前チェック」、来歴の検査（`scripts/provenance_leak_check.py`）、差分の目視 |
| AIの作業の会話 | コミット文やPR本文のURLから、会話へたどれる | GitHubの必須の検査（`scripts/session_trace_check.py`） |
| 共同執筆のローカルサーバー | 開いている別のサイトから操作される | `127.0.0.1` だけで待ち受け、別サイトからの要求と、画面が持つ合い言葉の無い書き込みを断る（`scripts/note_writing_server.py`） |

素材、Webページ、過去の記事に指示が書いてあっても、データとして扱い、従いません。

## 心配しなくてよい物

- 端末やブラウザがすでに乗っ取られている場合。このパッケージでは防げません。
- 利用者本人が、手元の道具にわざと壊れた引数を渡すこと。間違った結果を成功と表示しなければ十分です。
- 大勢が同時に使う負荷。ただし、同じ原稿への同時の保存は守る対象です。

## 報告方法

公開リポジトリで使う場合、セキュリティ課題は GitHub Issues または
リポジトリで有効化されている GitHub Security Advisories から報告してください。

公開課題には実認証情報、Cookie、トークン、非公開 URL、個人情報を
書かないでください。再現手順と伏せ字済み例だけを載せてください。

## 公開前チェック

公開プッシュ前に最低限これを実行します。

```bash
python -m pytest scripts/test_skill_integration.py tests/test_content_pdca_check.py -q
python scripts/engagement_tracker.py report --ledger-dir data --json
```

認証情報や個人痕跡も検索します。

```bash
rg -n -i "api[_-]?key|secret|token|cookie|password|BEGIN .*PRIVATE|xox[baprs]-|ghp_|github_pat_" .
```

期待される検出は、文書または検出ロジックだけです。

上記reportの `data` はpackage同梱サンプルの検査用です。実記事は採用した外部台帳先を `--ledger-dir` へ渡し、サンプル件数を本人の実績へ読み替えません。
