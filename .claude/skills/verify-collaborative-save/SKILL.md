---
name: verify-collaborative-save
description: 共同執筆の保存（`scripts/note_collaborative_session.py`）が、同時の保存、外部エディタでの編集、途中の停止と復旧のどの順番でも原稿を失わないかを、組み合わせの全部で確かめる形式検証。ロック、版の番号、復旧の記録、原稿の置き換えの順番を変えた時に使う。画面の見た目や生成した文章の確認には使わない。
---

# 共同執筆の保存を形式検証で確かめる

2つのプロセスと外部エディタが1つの原稿を触る時に、次の約束が守られるかを調べる。

- **NoLostUpdate**: 保存は、その人が見た版だけを置き換える。
- **NothingDestroyed**: NPSがどかした原稿は、元の場所か控え（`.nps-preserved-*`）に残る。
- **SettledIsConsistent**: 保存が動いておらず復旧の記録も無ければ、原稿は保存した状態と同じか、外で編集された物で、`conflicts` に出る。

## 動かす

```bash
.claude/skills/verify-collaborative-save/run.sh
```

`java` が要る。`tla2tools.jar`（v1.7.4）は、場所を引数で渡すか、渡さなければ公式の配布から取って中身を確かめる。1分以内に終わる。終了値は、予想どおりが0、予想と違うかモデルの見直しが要る時が1、動いていない時が2。

## 予想する結果

| 設定 | 意味 | 破れる約束 |
|---|---|---|
| `now.cfg` | 今のコード | なし |
| `unlocked.cfg` | 読み手がロックを取らない（0.3.42 まで） | NoLostUpdate |
| `unnumbered.cfg` | 見た版の番号を照らさない | NoLostUpdate |
| `destroyed.cfg` | どかした原稿を残さない | NothingDestroyed |
| `unjournaled.cfg` | 書く前に復旧の記録を残さない | SettledIsConsistent |
| `untold.cfg` | 今のコードで、外の編集をどかした保存が成功と出ないかを見る | EditorIsTold |

`untold` は今の弱点。ハッシュを照らした直後の外部編集はどかされて控えに残るが、保存は成功と出て、画面には知らせが無い。

`unlocked` は、このモデルを作る時に見つけて直した不具合。取り消される保存の途中を別のプロセスが読むと、その版の番号が後で別の版に付き、古い版からの保存が通って新しい版を上書きした。試験は `tests/test_note_collaborative_session.py` の `test_reader_in_another_process_never_sees_a_save_that_is_rolled_back`。

## 変更が当てはまるか

`synced.py` が、モデルの表す関数を最後に照らした時と比べる。変わっていると終了値1になり、`tests/test_collaborative_save_model.py` も落ちる。

1. 変えた所を `CollaborativeSave.tla` の注釈の関数と1つずつ照らす。
2. ロック、番号、記録、置き換えの順番が変わったなら、モデルを直す。文言だけなら直さない。
3. `run.sh` の6つが予想どおりになったら、`python .claude/skills/verify-collaborative-save/synced.py --write` で記録する。

予想と違う時は、破れた順番がコードでも起きるかを先に見る。起きるなら本物の不具合で、起きないならモデルの誤り。

## 確かめていないこと

- 範囲は、プロセス2つ、原稿1本、版5つ、外部編集2回、停止1回まで。
- 外部エディタが原稿を消す時と、開いたままのファイルへ書き足す時。後者は試験で見ている。
- フィードバックと対話の控え、AIの生成、undo/redo の中身。
- OSのロックが効かない共有フォルダ、停電でのディスクの欠け。
- ロックのファイル（`feedback/_themes/.writer.lock`）が無い時。読み手は、読んだ後にファイルができていれば読み直す。試験で見ている。
- `reload_draft`・`resolve_draft`。保存前のハッシュの照合が、通常の保存と違う。
