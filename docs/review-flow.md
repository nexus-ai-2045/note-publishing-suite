# 記事の確認と公開までの流れ

まず、どこで止まったかを見ます。下書きは記事用の作業場所に置きます。保存後は同じ記事を開き直し、手直しや画像、カードが残っているか照らし合わせます。

## どこで本人に渡すか

新しい記事では、本人がnoteで「公開する」または予約の確定を押します。担当は直前に記事・版・アカウント・日時を提示し、本人の操作後に結果を読み戻します。

```mermaid
stateDiagram-v2
    [*] --> Check
    state "資料と現在の版を検査" as Check
    state "不足を直す" as Repair
    state "先に必要な承認を照合" as Dependency
    state "本人が今回の案を確認" as Review
    state "今回の対象が承認済み" as Ready
    state "本人が公開条件を最終確認" as Handoff
    state "保存した記事を開き直す" as Saved
    state "予約中" as Scheduled
    state "一般公開を確認" as Public
    Check --> Repair : 資料や版を照合できない
    Repair --> Check : 資料をそろえた
    Check --> Dependency : 先に確かめる項目がある
    Dependency --> Check : 先行項目を確認した
    Check --> Review : 未承認または承認が失効
    Review --> Check : 採否を記録した
    Check --> Ready : 現在の版と承認が一致
    Ready --> Check : 次の確認項目へ
    Ready --> Saved : 下書き保存の許可を得て保存した
    Saved --> Repair : 原稿や表示が違う
    Saved --> Check : 同じ版で最終確認へ
    Ready --> Handoff : 公開前の確認がそろった
    Handoff --> Check : 対象や条件を変更した
    Handoff --> Scheduled : 本人が予約を確定し日時を照合
    Handoff --> Public : 本人の公開操作後に公開画面を照合
    Scheduled --> Public : 公開時刻後に読者の画面で照合
    Scheduled --> Check : 本文か設定を直した
    Public --> [*]
```

この図は新規記事の作業と、外部で確認する結果を示します。予約画面で本人に見える記事も、公開時刻の後で読者が読めることを確認します。

## 確認一覧の読み方

[承認の判定](../scripts/note_workflow_gate.py)は、調査報告と原稿を用意した後に使います。次の2行は一覧の表示順です。

- 原稿の構造を変えない場合。調査の採否 → 編集案 → 配置 → 設定 → 公開前の最終確認。
- 目次やリンク、挿絵などの構造を変える場合。調査の採否 → 配置 → 編集案 → 設定 → 公開前の最終確認。

設定には配置の承認が必要です。公開判定は調査・配置・設定の承認を前提に、公開対象と最終承認を照合します。各項目には対象版があります。変更後は一覧を取り直し、現在も有効な承認は生かします。

| 一覧の表示 | 次にすること |
| --- | --- |
| `check` | 不足した証拠や不一致を担当が直して、同じ版で再検査する。 |
| `dependency` | 表示された先行項目の承認を照合する。 |
| `review` | 対象、提案、変わった点を本人に見せる。 |
| `continue` | 承認された範囲で次へ進む。公開の最終操作は本人に渡す。 |

確認だけを行う例です。確認資料と設定を用意したら、パッケージの直下で3つの変数に実際の値を指定して実行します。

```sh
python3 scripts/note_workflow_gate.py --settings "${SETTINGS:?設定ファイルを指定}" --packet "${PACKET:?確認資料を指定}" --conversation-id "${CONVERSATION_ID:?本人と話した会話のIDを指定}" --list-gates
```

[承認の対象と有効期間](../references/note-workflow-review-contract.md) と [公開操作の境界](../skills/note-publication-gate/SKILL.md) を参照してください。既存記事の更新は、利用側が明示的に有効にした記事別の規則も照合します。
