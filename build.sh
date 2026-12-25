#!/usr/bin/env bash
# GitHub Actions で実行する: 公式データを取り直し、ガイドを public/index.html に作る。
# 取得に失敗した場合は、リポジトリに入っている前回のデータで作る（サイトは止めない）。
# SKIP_FETCH=1 を付けると取得を飛ばす（手元での確認用）。
set -u
ROOT="$(cd "$(dirname "$0")" && pwd)"
PY=""
for c in python3 python; do
  # Windows の python3 はストア案内だけの偽物があるので、実際に動くかで選ぶ
  if "$c" -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >/dev/null 2>&1; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then echo "[build] Python 3.9 以上が見つかりません"; exit 1; fi
"$PY" --version
mkdir -p "$ROOT/public"
cd "$ROOT/aion2_guide_tool/app" || exit 1
if [ "${SKIP_FETCH:-0}" = "1" ]; then
  echo "[build] 取得を飛ばしました（SKIP_FETCH=1）"
elif "$PY" -I -X utf8 fetch.py; then
  echo "[build] 公式データを取り直しました"
else
  echo "[build] 取得に失敗。前回のデータ（$(cat fetched.txt 2>/dev/null)）で作ります"
fi
"$PY" -I -X utf8 planner.py "$ROOT/public/index.html" || { echo "[build] ガイドの作成に失敗"; exit 1; }
test -s "$ROOT/public/index.html" || { echo "[build] 出力が空です"; exit 1; }
# 取得日時を固定した早見表だけを同梱し、各キャラのリンクは公開ガイドへ向ける。
sed 's|\.\./aion2_guide_tool/aion2_build_guide\.html#|./#|g' \
  "$ROOT/output/AION2-戦闘力優先-20261225.html" > "$ROOT/public/cp-20261225.html" || exit 1
test -s "$ROOT/public/cp-20261225.html" || exit 1
echo "[build] 完了: public/index.html $(wc -c < "$ROOT/public/index.html") bytes"
