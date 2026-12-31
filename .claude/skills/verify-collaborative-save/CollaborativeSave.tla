---- MODULE CollaborativeSave ----
\* 1つの原稿を、2つのプロセスと外部エディタが触る時の保存。
\* 対応するコードは scripts/note_collaborative_session.py。各操作の横に関数名を書く。
EXTENDS Naturals, FiniteSets
CONSTANTS Procs, MaxTexts, MaxEdits, MaxCrashes,
  LockedRead,   \* 読み手もファイルのロックを取る（_settled と _locked(write=False)）
  RevChecked,   \* 見た版の番号を照らす（mutate の expected_revision）
  Keeps,        \* どかした原稿を残す（_preserve_draft）
  Journaled     \* 書く前に復旧の記録を残す（_commit の transaction.json）
VARIABLES draft, sess, journal, lock, kept, owed, ext, texts, crashes, pc, view, mem, blind, silent
vars == <<draft, sess, journal, lock, kept, owed, ext, texts, crashes, pc, view, mem, blind, silent>>

None == 0
NoView == [rev |-> 0, txt |-> None]
NoMem == [new |-> None, oldDraft |-> None, oldSess |-> NoView]
NoLock == "free"
Fresh == texts + 1

Init == /\ draft = 1 /\ sess = [rev |-> 1, txt |-> 1] /\ journal = <<>> /\ lock = NoLock
        /\ kept = {} /\ owed = {1} /\ ext = {} /\ texts = 1 /\ crashes = 0
        /\ pc = [p \in Procs |-> "idle"] /\ view = [p \in Procs |-> NoView] /\ mem = [p \in Procs |-> NoMem]
        /\ blind = FALSE /\ silent = FALSE

Go(p, s) == pc' = [pc EXCEPT ![p] = s]

\* ---- get_theme: 記録の有無、状態、原稿の順に読む。食い違いは conflicts に出るので、画面は保存に進まない。
ReadStart(p) ==
  /\ pc[p] = "idle" /\ journal = <<>> /\ (LockedRead => lock = NoLock)
  /\ lock' = IF LockedRead THEN p ELSE lock
  /\ Go(p, "readState") /\ UNCHANGED <<draft, sess, journal, kept, owed, ext, texts, crashes, view, mem, blind, silent>>
ReadState(p) ==
  /\ pc[p] = "readState" /\ view' = [view EXCEPT ![p] = sess] /\ Go(p, "readDraft")
  /\ UNCHANGED <<draft, sess, journal, lock, kept, owed, ext, texts, crashes, mem, blind, silent>>
ReadDraft(p) ==
  /\ pc[p] = "readDraft"
  /\ IF draft = view[p].txt THEN Go(p, "seen") /\ view' = view
     ELSE Go(p, "idle") /\ view' = [view EXCEPT ![p] = NoView]
  /\ lock' = IF LockedRead THEN NoLock ELSE lock
  /\ UNCHANGED <<draft, sess, journal, kept, owed, ext, texts, crashes, mem, blind, silent>>

\* ---- mutate: ロックを取り、記録・版の番号・原稿のハッシュを見る。
Refuse(p) == Go(p, "idle") /\ view' = [view EXCEPT ![p] = NoView] /\ mem' = [mem EXCEPT ![p] = NoMem]
SaveStart(p) ==
  /\ pc[p] = "seen" /\ lock = NoLock /\ texts < MaxTexts
  /\ IF journal = <<>> /\ (RevChecked => view[p].rev = sess.rev) /\ draft = sess.txt
     THEN /\ lock' = p /\ texts' = Fresh /\ Go(p, "backup") /\ view' = view
          /\ mem' = [mem EXCEPT ![p] = [NoMem EXCEPT !.new = Fresh]]
     ELSE Refuse(p) /\ UNCHANGED <<lock, texts>>
  /\ UNCHANGED <<draft, sess, journal, kept, owed, ext, crashes, blind, silent>>

\* ---- _commit: 控えを読む、記録を書く、原稿をどかす、置く、状態を書く、読み戻す、記録を消す。
Backup(p) ==
  /\ pc[p] = "backup" /\ mem' = [mem EXCEPT ![p].oldDraft = draft, ![p].oldSess = sess]
  /\ Go(p, "journal") /\ UNCHANGED <<draft, sess, journal, lock, kept, owed, ext, texts, crashes, view, blind, silent>>
Journal(p) ==
  /\ pc[p] = "journal" /\ Go(p, "move")
  /\ journal' = IF Journaled THEN <<[draft |-> mem[p].oldDraft, sess |-> mem[p].oldSess]>> ELSE journal
  /\ UNCHANGED <<draft, sess, lock, kept, owed, ext, texts, crashes, view, mem, blind, silent>>
\* どかす操作は、保存・取り消し・復旧で同じ（_preserve_draft の rename）
Move(p, from, to) ==
  /\ pc[p] = from /\ draft' = None /\ Go(p, to)
  /\ kept' = IF Keeps /\ draft # None THEN kept \cup {draft} ELSE kept
Put(txt) == draft' = txt /\ owed' = owed \cup {txt}
MoveOld(p) ==
  /\ Move(p, "move", "link")
  /\ silent' = (silent \/ (draft \in ext /\ draft # sess.txt))
  /\ UNCHANGED <<sess, journal, lock, owed, ext, texts, crashes, view, mem, blind>>
Link(p) ==
  /\ pc[p] = "link"
  /\ IF draft = None THEN Put(mem[p].new) /\ Go(p, "state") ELSE Go(p, "undoMove") /\ UNCHANGED <<draft, owed>>
  /\ UNCHANGED <<sess, journal, lock, kept, ext, texts, crashes, view, mem, blind, silent>>
State(p) ==
  /\ pc[p] = "state" /\ sess' = [rev |-> sess.rev + 1, txt |-> mem[p].new] /\ Go(p, "verify")
  /\ blind' = (blind \/ view[p].txt # sess.txt)
  /\ UNCHANGED <<draft, journal, lock, kept, owed, ext, texts, crashes, view, mem, silent>>
Verify(p) ==
  /\ pc[p] = "verify" /\ Go(p, IF draft = mem[p].new THEN "close" ELSE "undoMove")
  /\ UNCHANGED <<draft, sess, journal, lock, kept, owed, ext, texts, crashes, view, mem, blind, silent>>
Finish(p) == Refuse(p) /\ lock' = NoLock
Close(p) ==
  /\ pc[p] = "close" /\ journal' = <<>> /\ Finish(p)
  /\ UNCHANGED <<draft, sess, kept, owed, ext, texts, crashes, blind, silent>>

\* ---- 取り消し（_commit の except）。原稿を戻せなければ、記録を残して終わる。
UndoMove(p) ==
  /\ Move(p, "undoMove", "undoLink")
  /\ UNCHANGED <<sess, journal, lock, owed, ext, texts, crashes, view, mem, blind, silent>>
UndoLink(p) ==
  /\ pc[p] = "undoLink"
  /\ IF mem[p].oldDraft = None THEN Go(p, "undoState") /\ UNCHANGED <<draft, owed, lock, view, mem>>
     ELSE IF draft = None THEN Put(mem[p].oldDraft) /\ Go(p, "undoState") /\ UNCHANGED <<lock, view, mem>>
     ELSE Finish(p) /\ UNCHANGED <<draft, owed>>
  /\ UNCHANGED <<sess, journal, kept, ext, texts, crashes, blind, silent>>
UndoState(p) ==
  /\ pc[p] = "undoState" /\ sess' = mem[p].oldSess /\ Go(p, "close")
  /\ UNCHANGED <<draft, journal, lock, kept, owed, ext, texts, crashes, view, mem, blind, silent>>

\* ---- _recover: 記録の控えへ戻す。戻せなければ、記録を残して終わる。
RecoverStart(p) ==
  /\ pc[p] = "idle" /\ lock = NoLock /\ journal # <<>> /\ lock' = p
  /\ mem' = [mem EXCEPT ![p] = [new |-> None, oldDraft |-> journal[1].draft, oldSess |-> journal[1].sess]]
  /\ Go(p, "undoMove") /\ UNCHANGED <<draft, sess, journal, kept, owed, ext, texts, crashes, view, blind, silent>>

\* ---- 外の出来事
Edit ==
  /\ Cardinality(ext) < MaxEdits /\ texts < MaxTexts /\ texts' = Fresh /\ draft' = Fresh
  /\ ext' = ext \cup {Fresh} /\ owed' = (owed \ {draft}) \cup {Fresh}   \* 上書きしたのはエディタ自身
  /\ UNCHANGED <<sess, journal, lock, kept, crashes, pc, view, mem, blind, silent>>
Crash(p) ==
  /\ crashes < MaxCrashes /\ pc[p] \notin {"idle", "seen"} /\ crashes' = crashes + 1
  /\ Refuse(p) /\ lock' = IF lock = p THEN NoLock ELSE lock
  /\ UNCHANGED <<draft, sess, journal, kept, owed, ext, texts, blind, silent>>

Next == Edit \/ \E p \in Procs :
  \/ ReadStart(p) \/ ReadState(p) \/ ReadDraft(p) \/ SaveStart(p) \/ Backup(p) \/ Journal(p) \/ MoveOld(p)
  \/ Link(p) \/ State(p) \/ Verify(p) \/ Close(p) \/ UndoMove(p) \/ UndoLink(p) \/ UndoState(p)
  \/ RecoverStart(p) \/ Crash(p)
Spec == Init /\ [][Next]_vars

\* 保存は、その人が見た版だけを置き換える。
NoLostUpdate == ~blind
\* NPSがどかした原稿は、原稿の場所か控えに必ず残る（エディタ自身が上書きした物は除く）。
NothingDestroyed == owed \subseteq (kept \cup {draft})
\* 保存が動いておらず、復旧の記録も無ければ、原稿は状態と同じか、外で編集された物（conflicts に出る）。
SettledIsConsistent == (lock = NoLock /\ journal = <<>>) => (draft = sess.txt \/ draft \in ext)
\* 今の弱点を見せるための規則: 外の編集をどかした時は、保存を成功にしない。
EditorIsTold == ~(silent /\ \E p \in Procs : pc[p] = "close" /\ sess.txt = mem[p].new)
====
