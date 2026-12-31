---
title: Note Publishing Suite 課題下書き
type: 持ち運び可能な課題下書き
status: active
created: 2026-06-08
publication_gate: human_review_required
external_action: none
tracker_required: false
---

# 課題下書き: Note Publishing Suite

## 保存競合と由来・previewの回帰検査

共同執筆の保存確認後に入る外部編集、再読込み中の再編集、初回作成中断、生成本文の空・省略blocks、異なる深さのpreview出力を合成fixtureで検査する。保全先の自動削除は実装しない。実機Windowsのopen-file移動とhardlink可否、実ブラウザ描画は別の受入として残し、ローカルテスト成功へ含めない。

## 課題: 0.3.22の実ブラウザ採用確認

記事別の告知草稿契約、保存後・公開後の末尾照合、native画像選択と埋込診断を実装した。
対象の回帰テストは成功したが、新helperの実Note操作は未確認。
正規版採用後、本人が依頼した記事で対象・本文・カード・画像を保全し、保存後の画面を読戻す。
予約記事の本人向け表示と一般公開後の確認は別に残す。

## 課題: 任意の調査品質ポリシーと承認済みフッター省略

既存research段階へ6分野の品質報告を接続し、資料の読戻し・観測日時・保存ハッシュ・鮮度・採否、既存feedbackに戻る5段階のPDCAを検査する。必要証拠の欠落や改変は停止し、将来の成果は計画として区別する。旧Markdown報告はポリシー未設定時に維持する。

フッターの明示的な省略と理由を承認済み計画へ含め、空linksと空nodesの一致時だけ許可する。旧計画の採用・必須リンク検査は維持する。検査成功は本文の真実性、実DOMの観測、公開の承認ではない。

検証: `python -m pytest tests/test_note_workflow_gate.py tests/test_note_editor_prepublish_verify.py`。欠落・不正形式・未読資料・日時・鮮度・再利用・適用外・承認失効・未承認省略を回帰検査する。

読書表示と由来レビューの分離はローカル回帰テストで確認する。公開・配布は人間レビュー後の別操作。

このファイルは外部追跡ツール非依存の作業分解メモ。

Linear、GitHub Issues、Notion、Obsidian、todo.md のどれにも転記できるが、
どれも必須ではない。Codex または Claude Code だけでこのパッケージを使える。

情報の基準源:
- `SKILL.md`
- `package.yaml`
- `issue-drafts.md`
- `skills/*/SKILL.md`
- `scripts/test_skill_integration.py`
- `data/note_drafts.json` は下書き台帳。
- `data/published_notes.json` は公開済み一次台帳。

現在の検証根拠:
- `python -m pytest scripts/test_skill_integration.py tests/test_content_pdca_check.py`
- `python scripts/pre_publish_check.py <draft.md>`
- 公開、予約投稿、SNS共有、外部告知は、このパッケージでは実行しない。

## 課題: 3部門設計と編集ツール拡張（クリップボード / 仮想プレビュー / 口述）

状態: 吸収済み（PR #25）

概要:
編集部の3部門設計を文書化し、note エディタ向けクリップボード橋渡し・仮想プレビュー・口述モードをパッケージに追加する。

受入条件:
- `docs/design/2026-09-11-three-departments.md` が追加されている。
- `scripts/clipboard_bridge.py` / `scripts/note_virtual_preview.py` と対応テストがある。
- `package.yaml` の `existing_scripts` に両スクリプトが宣言されている。
- パッケージ版が 0.2.27 に上がり CHANGELOG に記録されている。
- package-smoke / docs-sync が緑。

公開境界:
- Note 投稿、予約投稿、SNS 共有、外部告知は行わない。

## 課題: OSクリップボードの事前同意（PR #26）

状態: 吸収済み（PR #26）

0.2.28で利用者・端末・期限・操作範囲の同意ゲートを追加した。
検証範囲は CHANGELOG の0.2.28、運用契約は
`references/note-image-upload-automation-boundary.md` を参照する。
Mac実機確認は別途必要。

## 課題: Noteエディタ PDCA cycle 受領検査（PR #27）

状態: PRレビュー中（0.2.29）

概要:
失敗パターン台帳に加え、記事ごとに回した PDCA cycle の受領JSONを
`scripts/note_editor_pdca_cycle_check.py` で検査する経路を追加する。
1 action・前後DOM証跡・非公開・routeあたり最大2回の契約を
`note-editor-ops` / PDCA orchestration / package checks に配線する。

受入条件:
- cycle 受領 checker と `tests/test_note_editor_pdca_cycle_check.py` がある。
- package.yaml / note-editor-ops / orchestration から参照できる。
- パッケージ版が 0.2.29 に上がり CHANGELOG に記録されている。
- docs-sync / package-smoke が緑。

公開境界:
- Note 投稿、予約投稿、SNS 共有、外部告知は行わない。
- マージは人間レビュー後。

## 課題 1: パッケージ契約を検証する

状態: 吸収済み

概要:
親スキル、管理情報、README、6子スキルが Note 投稿支援パッケージの契約を満たすことを確認する。

受入条件:
- 親 `SKILL.md` に `idea`、`draft`、`qa`、`editor`、`gate`、`ledger` のルーティングがある。
- `package.yaml` に Codex / Claude Code 単体運用の前提がある。
- 6子スキルが `入力`、`手順`、`停止条件`、完了確認証跡を持つ。
- `publication_gate: human_review_required` と `external_action: none` が標準状態として明記されている。
- パッケージ検証テストが通る。

## 課題 2: 追跡ツールなしの実行互換性を保つ

状態: 吸収済み

概要:
Linear などの外部追跡ツールや別実行環境が無くても、Codex または Claude Code 単体で実行できる契約を保つ。

受入条件:
- `tracker_required: false` が管理情報と課題下書きにある。
- Linear、GitHub、Slack、Drive などの連携口は任意と明記されている。
- 外部追跡ツールが無い場合でも、親スキルと子スキルだけでワークフローを進められる。
- 追跡ツールへの転記は現在会話でユーザーが明示依頼した場合だけ行う。

## 課題 3: Spark/Sonnet ワーカー加速を任意に保つ

状態: 吸収済み

概要:
Spark/Sonnet ワーカーは速度改善の任意手段として残し、必須条件にはしない。

受入条件:
- 親 `SKILL.md` に実行保証がある。
- `package.yaml` に `optional_acceleration: true` と `required: false` がある。
- Codex の任意ワーカーが `spark`、Claude Code の任意ワーカーが `sonnet` として記録されている。
- ワーカーが無い場合は `parent_runtime_sequential` で同じ分担粒度を順に処理する。
- ワーカーには認証情報、Cookie、非公開URL、公開/予約/送信権限、リポジトリ公開範囲変更権限を渡さない。
- ワーカー出力は親実行環境が出典、差分、テスト、公開ゲートを確認してから採用する。

## 課題 4: 1つのローカル Note 下書きを QA 領域に通す

状態: 吸収済み（fixture パッケージ経路・2026-08-28）

概要:
任意のローカル下書きを `qa` 段階に通し、Note 投稿前検査の流れが運用可能であることを確認する。

受入条件:
- 下書き frontmatter に `article_lane`、`source_mode`、`based_on`、
  `allowed_use`、`not_allowed`、`editor_test_allowed` があり、
  出典パック / 骨子 / 姿勢メモの役割が分かる。
- `scripts/note_preview.py` でプレビューを生成または生成手順を確認できる。
- `scripts/pre_publish_check.py <draft.md>` が実行できる。
- `scripts/note_fact_check.py local <draft.md>` の要確認候補を記録できる。
- `scripts/note_diff_check.py` は比較対象がない場合、未実行理由を記録する。
- 警告が残る場合は `note-draft-production` へ戻る。

証跡:
- 着想で `content/drafts/sample-note-prepublish-fixture.md` を採用。
- `python scripts/run_local_draft_qa_proof.py --json` で
  `data/local_draft_qa_stop_before_publish_evidence.json` を再生成。
- `overall: stopped_before_publish`、`external_actions_performed: []`、
  `publication_actions_performed: []`。
- 実記事 live と Note エディタ引き継ぎは課題 5 / axis-3 側。

## 課題 5: 公開せずに Note エディタ引き継ぎを確認する

概要:
Note エディタ反映段階を公開なしで通し、下書き保存までの境界と停止点を確認する。

受入条件:
- 反映対象記事、タイトル、本文、タグ、TOP画像状態、マガジン状態を確認する。
- Note エディタへの反映が可能な場合でも、公開/予約確定ボタンの手前で停止する。
- 画像アップロードは完全自動化前提にせず、未確認または手動確認として記録する。
- エディタ反映後の差分確認が可能なら実施し、不可なら理由を記録する。
- 外部公開、SNS共有、告知は実行しない。

## 課題 6: 公開後台帳手順を定義する

概要:
公開後にだけ使う台帳更新手順を、SNS共有と分離したまま運用可能にする。

受入条件:
- `scripts/post_publish.py --dry-run` の接続または help/import 確認ができる。
- `data/published_notes.json` に記録する項目が明記されている。
- `data/note_drafts.json` からの扱いが明記されている。
- `--x-text` と `--x-schedule` はパッケージ内で使用禁止とする。
- 公開URL、公開状態、表示日時が未確認なら台帳更新しない。

## 完了: PR単位のドキュメント同期を検査する

状態: 実装済み・人間レビュー待ち

- `package.yaml`に生成物、必須文書、変更path対応を定義した。
- `scripts/docs_sync_check.py`をローカルとCIで共用する。
- PR workflowは`contents: read`だけを使い、失敗時はJSONとpatch artifactを残す。
- CIからcommit、push、PR編集は行わない。

## 課題: note 公式ノウハウの取り込み

- note 公式 (ヘルプセンター / 公式マガジン / クリエイター向け記事) の執筆・タグ・目次・公開時間のノウハウを一次情報として収集し、references/ に落とす。
- 収集前に skill 本文へ「公式が言っていること」として書かない (作文禁止)。
- 担当: 未割当 / 状態: 未処理

## 課題: 埋め込み・目次・段落内改行のエディタ制約ドキュメント

状態: 吸収済み

- HTML 貼り付けで再現できない note エディタ機能 (リンクカード埋め込み / 目次 / Shift+Enter の段落内改行) を実測ベースで文書化し、editor-prepublish skill の手動境界リストに反映する。
- 実測済み: Shift+Enter は同一 `p` 内の `<br>` / URL 埋め込みは URL 単独行の Enter 後に `figure[data-src]` + `iframe.note-embed`（Note記事カード。外部記事カードの検査契約は正本referenceの追記参照） / 目次は `table-of-contents` + `toc` 属性 / 大見出しは `H2` / 小見出しは `H3`。
- 復旧境界: 埋め込み変換後と目次挿入後の `Control+Z` 1回では DOM が残ったため、誤位置は手動削除/復旧確認へ戻す。
- URL 行が通常リンクのまま残る、または埋め込みカード位置を実測確認できない場合は、本文崩れを避けて手動境界として報告する。
- 行き先: `references/note-editor-live-constraint-boundaries.md` / linebreak・figure gates / note-editor-ops

## 末尾リンク選定の検査

記事ごとの制作計画と供給snapshotの照合を実装。空計画、未レビュー、誤シリーズ、
欠落、余分、順序、重複、形式の取り違えをCLI試験で検査する。
実DOM取得・公開承認・runtime配布の有効化はこのfixture試験では保証しない。

## 版ごとの人間承認: ローカル実装と残る運用境界

`note_workflow_gate.py` の3経路、承認欠落、対象・会話・版の不一致、最終人間操作をfocused testで確認する。既存の由来・著者性・公開前QAと接続して利用する。任意のAI runtimeのBrowser直接操作までcheckerだけで強制しない。trusted runtimeが本人発言の参照を照合し、実画面とpacketの一致を確認する責務は残る。実記事の承認・保存・設定確認・公開は本変更のテストに使わない。

## 公開後処理・確認一覧の受入

ローカル公開観測、不正入力停止、台帳の冪等性／未知field保全／復旧、承認失効、候補タグと選択済みタグの区別を回帰検証する。汎用Browser接続・workspace固有CLI・定期収集は別受入とする。公開配送と人間レビューは未実施。


## ローカル統合候補の検証と残務（2026-10-06）

上流0.2.40と既存worktree差分の統合候補を作成。検索・編集session・原稿保全・目次・論点対応・packet・POSIX pointerを照合する。直接ブラウザ操作へのworkflow自動強制、見出しの意味、画像採否、マーケティングと公開前PDCAの強制接続は未保証。Darwin ACL修復は中断状態で独立残務。公開配送は別レビュー対象。

## 課題: URL単一入力ガードの救済

旧枝の `note_editor_guarded_input.mjs` と既存の34ケースを現行mainへ移植し、親suite・editor・ops・PDCAへ入口説明を接続する。workflow承認、surface指定、利用者の同意、既存Python/Orca経路を保持する。pendingでの二重入力とblocked後の変更を停止し、本文・目次・リンクの前後照合を隔離Tabで検査する。

実ブラウザでのTab API互換性とURLカード変換は別の受入確認が必要。実記事への入力・保存・公開はローカル検査に含めない。

## 同名module混在の回帰

共通loaderの回帰で、rootの `pre_publish_check` 先行import、偽の公開module、異なるpackage配置、取得後の遅延import、同じ配置のstate/class identity、初期化失敗後の再取得を確認する。通常CIの `tests` 収集へ含め、workspace側の接続も同じAPIで検査する。局所回帰の成功を全体CIや全AI実機受入の完了へ読み替えない。


入力ガードの回帰検査は読取り失敗・対象変更・保護本文変更・カード読込み・深いDOMの転送・上限到達を含む。実画面は専用の非公開fixtureで別に検証する。


既存記事更新の回帰検査：既定拒否、実原稿・設定hash、予約・共有矛盾、不正な公開後receiptと内部制作IDを検査する。


共通由来確認は既存のB5と汎用episodeの原文hash・引用・現稿対応を検査する。他担当のUI変更は今回の移設へ含めない。

## 外部レビューの論点保持

原回答の引用、過去論点、本人採否、現稿反映、検証版の負例を合成データで検査する。実`CLI`からの停止と、理由つき却下・保留が強制採用にならない正例を保持する。意味対応の未確認や言い換えは未知として返し、本人採否を推定しない。

## 速さと、編集画面の原稿の保持

短縮の検査は全部の段落を比べた時との一致、共同執筆の保存は書く量が保存の回数で増えない事と、0.3.45 までの履歴を続きから戻せる事を検査する。編集画面は、書き戻した段落が原稿の書き方と一致する正例と、内容が減る段落を編集させない負例を検査する。
