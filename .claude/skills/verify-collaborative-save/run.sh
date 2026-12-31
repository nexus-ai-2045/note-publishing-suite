#!/usr/bin/env bash
# 共同執筆の保存の形式検証を一度に流す。使い方: run.sh [tla2tools.jar の場所]
# 場所を渡さない時は、公式の配布から取り、sha256を確かめて使う。終了値: 0=予想どおり 1=予想と違う・要見直し 2=動いていない
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
out="$(mktemp -d "${TMPDIR:-/tmp}/verify-collaborative-save.XXXXXX")"
jar="${1:-${TLA2TOOLS:-}}"
want=936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88
if [[ -z "$jar" ]]; then
  jar="$out/tla2tools.jar"
  curl -fsSL -m 100 -o "$jar" https://github.com/tlaplus/tlaplus/releases/download/v1.7.4/tla2tools.jar || { echo "tla2tools.jar を取れません"; exit 2; }
  [[ "$(python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$jar")" == "$want" ]] || { echo "tla2tools.jar の中身が、確かめた版と違います"; exit 2; }
fi
status=0
python3 "$here/synced.py" || status=1
expect() { # 設定 破れるはずの規則（無ければ空）
  mkdir "$out/$1"
  "${JAVA:-java}" -XX:+UseParallelGC -cp "$jar" tlc2.TLC -workers auto -metadir "$out/$1" -config "$here/$1.cfg" "$here/CollaborativeSave.tla" >"$out/$1.log" 2>&1 || true
  local broken
  broken="$(sed -n 's/^Error: Invariant \([A-Za-z]*\) is violated.*/\1/p' "$out/$1.log")"
  if [[ -z "$broken" ]] && ! grep -q '^Model checking completed. No error has been found' "$out/$1.log"; then
    echo "$1: 検査が動いていません。$out/$1.log を見てください"; status=2; return
  fi
  if [[ "$broken" == "$2" ]]; then echo "$1: 予想どおり（破れた規則: ${2:-なし}）"
  else echo "$1: 予想と違います（破れた規則: ${broken:-なし}、予想: ${2:-なし}）"; [[ $status == 2 ]] || status=1; fi
}
expect now ""                              # 今のコード
expect unlocked NoLostUpdate               # 読み手がロックを取らない（0.3.42 まで）
expect unnumbered NoLostUpdate             # 見た版の番号を照らさない
expect destroyed NothingDestroyed          # どかした原稿を残さない
expect unjournaled SettledIsConsistent     # 復旧の記録を残さない
expect untold EditorIsTold                 # 今の弱点: 直前の外部編集をどかしても、保存は成功と出る
echo "evidence: $out"
exit "$status"
