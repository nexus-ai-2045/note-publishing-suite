---
title: Note Publishing Suite README
type: スキルパッケージREADME
status: active
created: 2026-06-08
publication_gate: human_review_required
---

# Note Publishing Suite（NPS）

**記事の企画から下書き保存までを支援。公開は、人が決める。**

Codex / Claude Code で使える、note 記事制作のスキルパッケージです。メモ、会話、資料から本人の言葉を生かした原稿を作り、読書用プレビュー・公開前検査・Note エディタ反映を支援します。

![素材からNote下書き保存までの工程と、人が判断する公開停止線](assets/note-publishing-workflow.svg)

パッケージ版: `0.3.49` ／ [MIT License](LICENSE)

## 今どこで止まっているか

- 原稿があるときは [承認から公開までの状態遷移図](docs/review-flow.md) で、資料の不足、先に必要な承認、本人の判断待ちを見分けられます。
- 保存先はこのパッケージの外に作る記事用フォルダです。外部の台帳やデータベースとの接続は、利用側が設定します。
- 開発時は [操作の検証手順](.agents/skills/verify-nps/SKILL.md) で、仮の原稿を使って保存・承認の境界を確かめられます。

## 使い方: NPS として使う（3分）

必要なものは POSIX sh、Python、git と Codex または Claude Code です。Windows は PowerShell も使えます。

### 1. 取る・確かめる

```bash
git clone https://github.com/nexus-ai-2045/note-publishing-suite.git
cd note-publishing-suite
sh scripts/verify_public_package.sh
```

Windows の検証:

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/verify_public_package.ps1
```

この verifier は Python と git も使って各 checker を実行するため、先に利用可能か確かめてください。ローカル検証（`verify:local`）は公開操作を行わず、`embedded copy` と `standalone clone` の契約を確認します。Windows の実行ポリシー変更はこのプロセスだけです。

### 2. 保存先を選び、スキルを登録する

先に記事用の workspace を package の外に作成します。以下の `../my-note-workspace` は、自分が使う保存先に置き換えてください。

| 環境 | 登録コマンド |
| --- | --- |
| macOS / Linux · Codex | `NOTE_SKILL_RUNTIME=codex bash adapters/claude-code/install.sh ../my-note-workspace` |
| macOS / Linux · Claude Code | `bash adapters/claude-code/install.sh ../my-note-workspace` |

Windows · Codex:

```powershell
pwsh -NoProfile -File adapters/codex/install.ps1 `
  -PackageRoot (Resolve-Path .) `
  -WorkspaceRoot (Resolve-Path ../my-note-workspace)
```

登録するのは package への参照（pointer）だけです。個別設定・Note ログイン・画像アップロードはまだ完了していません。初めて使う際は [初回設定の案内](references/note-workflow-review-contract.md#初回設定の案内) に従い、保存先・読み取り許可範囲・文体参照を本人と決めます。採用済み設定があれば再利用し、読戻しに失敗すれば制作を止めて修正します。

### 3. 最初の依頼例

Codex / Claude Code のチャットで次のように頼みます。

```text
note-publishing-suite で進めて。初回設定から案内して。
読んでよい素材フォルダは <ここだけ>。
この素材から記事候補を3つ出して。公開・予約・SNS共有はしない。
```

| やりたいこと | 依頼の例 |
| --- | --- |
| 企画 | 「このメモから記事候補を3つ」 |
| 執筆・改稿 | 「候補1でnoteの下書きを書いて」「この下書きを直して」 |
| 確認 | 「読書用プレビューと公開前検査を出して」 |
| Note 反映 | 「Noteの下書きへ反映して。公開はしない」 |

動画は不要です。初めての利用を確かめるには [USER_TEST.md](USER_TEST.md) を使います。合格しても公開の承認にはなりません。

## 基本ワークフロー

制作工程は、本文を作るための流れです。承認チェックの名前や順序とは区別します。

| 工程 | 主な成果物・入口 |
| --- | --- |
| 素材・意図・構成 | 本人の言葉・記事候補・骨組み — [企画](skills/note-idea-intake/SKILL.md) |
| 調査 | 必要な一次資料・根拠を確認 — [下書き制作](skills/note-draft-production/SKILL.md) |
| 執筆 | 承認済みの意図・構成と調査を反映した原稿 — [下書き制作](skills/note-draft-production/SKILL.md) |
| 本文確認 | 読書用プレビュー・事実確認・構造検査 — [投稿前QA](skills/note-prepublish-qa/SKILL.md) |
| 公開素材・設定 | 扉絵・タグ・目次・リンク等を照合し、承認された対象へ下書き保存 — [エディタ反映](skills/note-editor-prepublish/SKILL.md) |
| 最終公開確認 | [公開ゲート](skills/note-publication-gate/SKILL.md)で停止。公開後だけ[台帳を照合](skills/note-postpublish-ledger/SKILL.md) |

人が判断すべき意図・構成・採否・公開条件と、機械が検査できる証拠・版・構造を分けます。承認の対象・失効理由は人に示し、AIが本人の採否を代行しません。

workflow review packet の承認チェックは通常 `research` → `edit` → `layout` → `settings` → `publish` の順です。構造編集でレイアウト承認が先に必要な場合は `layout` が `edit` に先行します。機械検査や先行承認が不足する間は、本人への確認を先に求めません。素材調査そのものではなく、調査結果の読戻し・採否を確認する `research` など、制作工程と一対一には対応しません。依存関係・実際の実行可否は既存の `note_workflow_gate.py --list-gates` と[レビュー契約](references/note-workflow-review-contract.md)で確認します。

制作中の読書プレビューは `note_virtual_preview.py`、編集診断は `--diagnostics`、由来レビューは `note_preview.py --review-provenance` を使います。本人の口調・無断短縮防止・保留扱いは[著者性と構造の契約](references/note-draft-authority-and-layout-contract.md)に従います。

## できること

| できる | 自動では行わない |
| --- | --- |
| 指定素材から記事候補・原稿を作成、改稿 | 許可範囲外の素材を読む、本人が言っていない意見を書く |
| 事実・構造・根拠の検査、プレビュー | 記事内容の正しさやNote実際の表示を完全保証 |
| 条件を満たすブラウザでエディタへ反映・下書き保存 | ログイン・画像アップロードの常時成功を保証 |
| 公開後の観測、台帳・改善案 | PV・SEO・おすすめ掲載の成果を保証、SNS共有・外部告知 |

共同執筆のローカル画面・保存・再開については [共同執筆の操作](docs/collaborative-writing.md) へ。公開済み記事を更新する場合は [公開後の照合](references/post-publish-context-proof.md) と `verify_published_update.py` を使います。

## 制約と安全設計

**停止線：公開・予約投稿・SNS共有は自動では行いません。**

`publication_gate: human_review_required`

- 読み取り許可範囲と外部workspace設定を守る。本人の過去の採否を再利用する。
- 本人の言葉・外部事実・AI整理・保留を区別し、同じ原稿版で検査する。
- Note への書込みには現在の会話で対象の明示承認が必要。対象変更や別ブラウザへの切替を黙って行わない。
- 接続不能・未保存・承認不足は停止。下書き保存と最終公開の人間判断を分ける。

既存公開記事の明示依頼済み修正の任意例外は、利用側の採用policyと現稿・保存後一致・QAを満たす場合に限定されます。新規公開・予約・SNS共有・未承認操作には適用しません。

失敗は記録し、再発防止できるものを既存の検査器に反映します（[保証ラチェット](docs/advanced-usage.md#保証ラチェット)）。

## Note エディタの境界

リンクカードはURLを単独行に置いて Enter し、DOMを確認します。同期しない・固定座標が必要な場合は手動境界へ切り替えます。画像の完全自動取込みは保証しません。

- 操作入口: [note-editor-ops](skills/note-editor-ops/SKILL.md)
- [機能棚卸し](references/note-editor-capability-inventory.md) / [1 cycle・1 action](references/note-editor-pdca-orchestration.md) / [実画面の制約](references/note-editor-live-constraint-boundaries.md)
- [画像アップロード停止線](references/note-image-upload-automation-boundary.md) / `scripts/note_image_upload_boundary_check.py`
- 公式情報や制約調査: [note-official-guidance-intake](skills/note-official-guidance-intake/SKILL.md) / [note-editor-constraint-debug](skills/note-editor-constraint-debug/SKILL.md)

## 入口と詳しい資料

| 目的 | 参照先 |
| --- | --- |
| スキルの使い方・実行契約 | [SKILL.md](SKILL.md) / [package.yaml](package.yaml) / [PROJECT_SSOT.md](PROJECT_SSOT.md) |
| 制作・検査の詳細 | [詳細ガイド](docs/advanced-usage.md) / [レビュー契約](references/note-workflow-review-contract.md) |
| 根拠と本文の由来 | [provenance設計](references/note-article-provenance-design.md) |
| 公開準備・セキュリティ | [PUBLIC_READY.md](PUBLIC_READY.md) / [PUBLIC_RELEASE_CHECKLIST.md](PUBLIC_RELEASE_CHECKLIST.md) / [SECURITY.md](SECURITY.md) |
| 計画・変更履歴 | [ROADMAP.md](ROADMAP.md) / [CHANGELOG.md](CHANGELOG.md) |
| 動画を作りたい場合（任意） | [デモの置き場・台本](assets/demo/README.md) / [storyboard.md](assets/demo/storyboard.md) |

<details>
<summary>CLIによる原稿検査・レビュー例（必要な場合だけ）</summary>

```bash
python scripts/review_draft.py build-context-card <draft> --json
python scripts/review_draft.py review-draft <draft> --json
python scripts/run_local_draft_qa_proof.py <draft> --output <workspace-output.json> --json
python scripts/note_editor_prepublish_verify.py data/note_editor_prepublish_observation.fixture.json --json
```

既存記事の起稿・修正前は、採用済みsettingsから現稿と記事別の採否履歴を読戻します（[設定・読戻し契約](references/note-workflow-review-contract.md#利用者が選ぶ設定正本と毎回の読戻し)）。

```bash
python scripts/note_feedback.py --readback --settings USER_SETTINGS_PATH --article-id ARTICLE_ID --source SOURCE_SNAPSHOT --draft CURRENT_DRAFT
```

由来付きの下書き（`source_pack_locked_with_user_speech_priority`）では、本人・AIのつなぎ・資料の事実・保留を色分けしたレビューHTMLで確認できます。修正箇所は見出しまたは本文の短い引用で特定します。保留が残れば公開本文候補を出力しません。

```bash
python scripts/provenance_label_check.py <draft.md> --json
python scripts/note_preview.py <draft.md> --review-provenance -o <review.html>
python scripts/provenance_label_check.py <draft.md> --public-output <public-body.md>
python scripts/provenance_leak_check.py --scope changed
```

個別denylistは `data/provenance_leak_policy.local.json` に置き、公開パッケージへ直書きしない設計です。任意の外部レビューの論点保持は[レビュー契約](references/note-workflow-review-contract.md#外部レビューの論点を次稿へ持ち越す)を参照してください。意味の網羅性と本人性は構造検査だけでは保証しません。

</details>

## 詳しい制作・開発手順

<details>
<summary>開発者向け：検査・生成・変更履歴</summary>

- ローカルテスト: `python -m pytest -q`（`requirements-dev.txt` を入れてあれば `-n auto` を足すと並列で動く）。CIの実行条件・対象OSは [.github/workflows/test.yml](.github/workflows/test.yml) を正本とし、全必須jobの合格を確認します。
- 文書同期: `python scripts/docs_sync_check.py --base-ref origin/main`。再生成は `python scripts/render_readme.py`。
- 版管理: `scripts/bump_package_version.py` による自動採番。
- 公開本文の取得・差分確認: `scripts/fetch_note_body.js` / `scripts/note_diff_check.py`。
- 詳細は [開発・検証](docs/advanced-usage.md#開発検証) と [毎回の開発検査](docs/advanced-usage.md#毎回の開発検査) を参照。

日本語の完了報告は `python scripts/japanese_closeout_language_check.py --json` で検査し、下書き解除済み・未マージPR・マージ済み・マージ可能などの状態を区別します。誤った状態語は構造バグとして出力ゲートを直します。コマンド、ファイルパス、URL、SHA、識別子は原文のまま扱います。

</details>

## ライセンス

[MIT License](LICENSE)。利用者のworkspaceに保存する原稿・画像・採否履歴の権利は変更しません。
