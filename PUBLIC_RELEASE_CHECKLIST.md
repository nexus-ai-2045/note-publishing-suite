# 公開リリース確認表

Note Publishing Suite を公開 GitHub リポジトリにプッシュする前の確認リストです。

## 対象リポジトリ

- remote が意図した Nexus organization / repository を指している。
- git author name / email が公開リポジトリに適している。
- リリース用コミットに無関係なローカル作業ツリー変更を含めていない。

## プライバシーとシークレット

- 非公開ハンドル、個人名、個人メール、ローカルパスを検索した。
- 認証情報、トークン、Cookie、非公開 URL、API キーを検索した。
- `data/*.json` が空、または共有可能な台帳例だけを含む。
- 未公開記事下書き、非公開出典ノート、個人素材が追跡ファイルに入っていない。

## パッケージ品質

- `README.md` が日本語でパッケージの目的と使い方を説明している。
- `README.rendered.html` を `README.md` から再生成した。
- `SKILL.md` と全子スキルが同じ公開境界を説明している。
- `package.yaml` が現在のファイル / スクリプトを指している。
- `scripts/post_publish.py` はローカル台帳専用で、SNS 投稿オプションを持たない。
- `LICENSE`、`SECURITY.md`、`PUBLIC_READY.md` が root にある。
- `PUBLIC_READY.md` に未実行の外部検証と人間レビューゲートを明記している。
- `scripts/docs_sync_check.py`が成功し、README生成物と関連文書が同期している。
- `.github/workflows/test.yml` の権限が `contents: read` で、文書同期の検査がリポジトリや PR を書き換えない。
- Browser transport復旧はread-only計画専用で、公開packageがprocess終了や人間承認の真正性確認を行わない。
- Linuxの通常テストとWindows installer smokeがCIで分離され、両方の結果を確認できる。

## 検証

CIと手元は全テストを回す（`python -m pytest -q`。CIは `-n auto` を足し、同じ試験を並列で動かす）。対象は `pytest.ini` が持つ。
CIは同じコマンドを Ubuntu で、installer のテストを Windows で実行し、pointer検査と各OSの public package verifier も実行する。
片方のOSの成功で他方を代替しない。
共同執筆画面は既存のwriting-impact、package/pointer/version、docs-sync、名義・秘密情報の保証は別に維持する。

```powershell
sh scripts/verify_public_package.sh
python -m pytest -q
python -m pytest tests/test_review_draft_cli.py -q
python scripts/engagement_tracker.py report --ledger-dir data --json
python scripts/note_image_upload_boundary_check.py --json
python scripts/note_editor_prepublish_verify.py data/note_editor_prepublish_observation.fixture.json --json
python scripts/review_draft.py review-draft content/drafts/sample-note-prepublish-fixture.md --json
python scripts/render_readme.py
python scripts/docs_sync_check.py --base-ref origin/main
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/verify_public_package.ps1
```

## プッシュ前の人間判断

- 公開プッシュは、現在の会話で対象リポジトリと可視化される差分を明示してから行う。
- リポジトリ公開範囲変更は、この確認表とは別にリポジトリ別確認を取る。
- Note 公開、予約投稿、SNS 共有、外部告知は、このパッケージ更新とは別承認で扱う。

## 末尾選定変更の確認

- [ ] 候補差分の人間レビューとpublic push/PR承認。
- [ ] 同一HEADのCIと独立レビュー。
- [ ] 配布先と利用側の有効化、対象記事の実DOM観測（別境界）。

## 初回導入と検査経路の更新

初回設定は既存のworkspace契約で案内し、実記事の保存先はsettings読戻しのstorageから解決する。packageの利用許諾はLICENSEのMIT。全テストは既存test workflowで毎回実行する。検査結果・本人による初回UAT・公開許可は別に判定する。

上記reportの `data` はpackage同梱サンプルの検査用です。実記事は採用した外部台帳先を `--ledger-dir` へ渡し、サンプル件数を本人の実績へ読み替えません。
